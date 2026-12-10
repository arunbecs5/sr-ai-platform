"""Knowledge base management API."""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field
from typing import Any

from ai_platform_runtime.api.middleware.auth import AuthContext, get_auth_context
from ai_platform_runtime.services.knowledge_service import KnowledgeService
from ai_platform_runtime.config.settings import get_settings
from ai_platform_runtime.api.dependencies.database import get_pool
from ai_platform_runtime.infrastructure.qdrant.qdrant_store import QdrantVectorStore
from ai_platform_runtime.infrastructure.storage.local_storage import LocalStorageClient
from ai_platform_core.embeddings.providers.ollama_embedding import OllamaEmbeddingProvider

router = APIRouter(prefix="/knowledge-bases", tags=["knowledge"])


# --- Schemas ---

class CreateKBRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    chunk_strategy: str = Field(default="recursive", pattern="^(fixed|recursive|heading)$")
    chunk_size: int = Field(default=512, ge=100, le=2048)
    chunk_overlap: int = Field(default=50, ge=0, le=500)


class KBResponse(BaseModel):
    id: str
    name: str
    description: str | None
    collection_name: str
    embedding_model: str
    chunk_strategy: str
    chunk_size: int
    chunk_overlap: int
    document_count: int
    total_chunks: int
    status: str
    created_at: str


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)
    score_threshold: float = Field(default=0.3, ge=0, le=1)


class SearchResultItem(BaseModel):
    chunk_id: str
    score: float
    content: str
    document_id: str | None
    document_name: str | None
    page_number: int | None
    section_title: str | None


class DocumentUploadResponse(BaseModel):
    id: str
    original_filename: str
    status: str
    chunk_count: int | None = None


# --- Dependency ---

def get_knowledge_service() -> KnowledgeService:
    settings = get_settings()
    vector_store = QdrantVectorStore(
        host=settings.qdrant.host, port=settings.qdrant.port,
        api_key=settings.qdrant.api_key,
    )
    embedding = OllamaEmbeddingProvider(base_url=settings.llm.ollama_base_url)
    storage = LocalStorageClient(settings.storage.local_base_path)
    return KnowledgeService(
        vector_store=vector_store,
        embedding_provider=embedding,
        storage=storage,
        embedding_model=settings.embedding.default_model,
        embedding_dimensions=settings.embedding.dimensions,
    )


# --- Routes ---

@router.post("", status_code=201)
async def create_knowledge_base(
    body: CreateKBRequest,
    auth: AuthContext = Depends(get_auth_context),
    service: KnowledgeService = Depends(get_knowledge_service),
) -> KBResponse:
    kb = await service.create_knowledge_base(
        tenant_id=auth.tenant_id,
        product_id=auth.product_id,
        name=body.name,
        description=body.description,
        chunk_strategy=body.chunk_strategy,
        chunk_size=body.chunk_size,
        chunk_overlap=body.chunk_overlap,
    )
    return _to_kb_response(kb)


@router.get("")
async def list_knowledge_bases(
    auth: AuthContext = Depends(get_auth_context),
    service: KnowledgeService = Depends(get_knowledge_service),
) -> list[KBResponse]:
    kbs = await service.list_knowledge_bases(auth.tenant_id, auth.product_id)
    return [_to_kb_response(kb) for kb in kbs]


@router.get("/{kb_id}")
async def get_knowledge_base(
    kb_id: str,
    auth: AuthContext = Depends(get_auth_context),
    service: KnowledgeService = Depends(get_knowledge_service),
) -> KBResponse:
    kb = await service.get_knowledge_base(kb_id, auth.tenant_id)
    if not kb:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    return _to_kb_response(kb)


@router.post("/{kb_id}/documents", status_code=202)
async def add_document_to_kb(
    kb_id: str,
    file: UploadFile = File(...),
    auth: AuthContext = Depends(get_auth_context),
    service: KnowledgeService = Depends(get_knowledge_service),
) -> DocumentUploadResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename required")

    file_data = await file.read()
    try:
        result = await service.add_document(
            kb_id=kb_id,
            tenant_id=auth.tenant_id,
            product_id=auth.product_id,
            user_id=auth.user_id,
            filename=file.filename,
            content_type=file.content_type or "application/octet-stream",
            file_data=file_data,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Indexing failed: {e}")

    return DocumentUploadResponse(
        id=result["id"],
        original_filename=result.get("original_filename", file.filename),
        status=result.get("status", "indexed"),
        chunk_count=result.get("chunk_count"),
    )


@router.post("/{kb_id}/search")
async def search_knowledge_base(
    kb_id: str,
    body: SearchRequest,
    auth: AuthContext = Depends(get_auth_context),
    service: KnowledgeService = Depends(get_knowledge_service),
) -> list[SearchResultItem]:
    try:
        results = await service.search(
            kb_id=kb_id,
            tenant_id=auth.tenant_id,
            query=body.query,
            top_k=body.top_k,
            score_threshold=body.score_threshold,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    return [SearchResultItem(**r) for r in results]


@router.delete("/{kb_id}", status_code=204)
async def delete_knowledge_base(
    kb_id: str,
    auth: AuthContext = Depends(get_auth_context),
    service: KnowledgeService = Depends(get_knowledge_service),
) -> None:
    deleted = await service.delete_knowledge_base(kb_id, auth.tenant_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Knowledge base not found")


def _to_kb_response(kb: dict) -> KBResponse:
    return KBResponse(
        id=kb["id"],
        name=kb["name"],
        description=kb.get("description"),
        collection_name=kb["collection_name"],
        embedding_model=kb["embedding_model"],
        chunk_strategy=kb["chunk_strategy"],
        chunk_size=kb["chunk_size"],
        chunk_overlap=kb["chunk_overlap"],
        document_count=kb.get("document_count", 0),
        total_chunks=kb.get("total_chunks", 0),
        status=kb.get("status", "active"),
        created_at=kb["created_at"],
    )
