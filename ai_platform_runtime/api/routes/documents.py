"""Document upload and management API."""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from pydantic import BaseModel
from typing import Any

from ai_platform_runtime.api.middleware.auth import AuthContext, get_auth_context
from ai_platform_runtime.services.document_service import DocumentService
from ai_platform_runtime.api.dependencies.database import get_pool
from ai_platform_runtime.infrastructure.storage.local_storage import LocalStorageClient
from ai_platform_runtime.repositories.document_repo import DocumentRepository
from ai_platform_runtime.config.settings import get_settings

router = APIRouter(prefix="/documents", tags=["documents"])


# --- Schemas ---

class DocumentResponse(BaseModel):
    id: str
    original_filename: str
    content_type: str
    file_size: int
    doc_type: str
    status: str
    page_count: int | None
    conversation_id: str | None
    job_id: str | None = None
    job_status: str | None = None
    created_at: str


class DocumentSectionResponse(BaseModel):
    id: str
    section_index: int
    title: str | None
    content: str
    page_number: int | None
    section_type: str


class DocumentListResponse(BaseModel):
    items: list[DocumentResponse]
    total: int


# --- Dependencies ---

def get_document_service() -> DocumentService:
    settings = get_settings()
    pool = get_pool()
    repo = DocumentRepository(pool)
    storage = LocalStorageClient(settings.storage.local_base_path)
    return DocumentService(repo, storage)


# --- Routes ---

@router.post("/upload", status_code=202)
async def upload_document(
    file: UploadFile = File(...),
    conversation_id: str | None = Form(None),
    doc_type: str = Form("attachment"),
    auth: AuthContext = Depends(get_auth_context),
    service: DocumentService = Depends(get_document_service),
) -> DocumentResponse:
    """Upload a document for attachment Q&A or knowledge base processing."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")

    file_data = await file.read()

    try:
        doc = await service.upload_and_process(
            tenant_id=auth.tenant_id,
            product_id=auth.product_id,
            user_id=auth.user_id,
            filename=file.filename,
            content_type=file.content_type or "application/octet-stream",
            file_data=file_data,
            conversation_id=conversation_id,
            doc_type=doc_type,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Document processing failed: {e}")

    return DocumentResponse(
        id=doc["id"],
        original_filename=doc["original_filename"],
        content_type=doc["content_type"],
        file_size=doc["file_size"],
        doc_type=doc["doc_type"],
        status=doc["status"],
        page_count=doc.get("page_count"),
        conversation_id=doc.get("conversation_id"),
        job_id=doc.get("job_id"),
        job_status=doc.get("job_status"),
        created_at=doc["created_at"],
    )


@router.get("/{document_id}")
async def get_document(
    document_id: str,
    auth: AuthContext = Depends(get_auth_context),
    service: DocumentService = Depends(get_document_service),
) -> DocumentResponse:
    doc = await service.get_document(document_id, auth.tenant_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    return DocumentResponse(
        id=doc["id"],
        original_filename=doc["original_filename"],
        content_type=doc["content_type"],
        file_size=doc["file_size"],
        doc_type=doc["doc_type"],
        status=doc["status"],
        page_count=doc.get("page_count"),
        conversation_id=doc.get("conversation_id"),
        created_at=doc["created_at"],
    )


@router.get("/{document_id}/sections")
async def get_document_sections(
    document_id: str,
    auth: AuthContext = Depends(get_auth_context),
    service: DocumentService = Depends(get_document_service),
) -> list[DocumentSectionResponse]:
    doc = await service.get_document(document_id, auth.tenant_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    sections = await service.get_document_sections(document_id)
    return [
        DocumentSectionResponse(
            id=s.get("id", ""),
            section_index=s.get("section_index", 0),
            title=s.get("title"),
            content=s.get("content", ""),
            page_number=s.get("page_number"),
            section_type=s.get("section_type", "text"),
        )
        for s in sections
    ]


@router.delete("/{document_id}", status_code=204)
async def delete_document(
    document_id: str,
    auth: AuthContext = Depends(get_auth_context),
    service: DocumentService = Depends(get_document_service),
) -> None:
    deleted = await service.delete_document(document_id, auth.tenant_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found")


@router.get("/conversation/{conversation_id}")
async def list_conversation_documents(
    conversation_id: str,
    auth: AuthContext = Depends(get_auth_context),
    service: DocumentService = Depends(get_document_service),
) -> DocumentListResponse:
    docs = await service.list_by_conversation(conversation_id, auth.tenant_id)
    items = [
        DocumentResponse(
            id=d["id"],
            original_filename=d["original_filename"],
            content_type=d["content_type"],
            file_size=d["file_size"],
            doc_type=d["doc_type"],
            status=d["status"],
            page_count=d.get("page_count"),
            conversation_id=d.get("conversation_id"),
            created_at=d["created_at"],
        )
        for d in docs
    ]
    return DocumentListResponse(items=items, total=len(items))
