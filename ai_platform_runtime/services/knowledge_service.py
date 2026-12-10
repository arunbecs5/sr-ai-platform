"""Knowledge base service — manages KB lifecycle, indexing, and retrieval."""
import uuid
import json
import structlog
from typing import Any

from ai_platform_core.interfaces.vector_store import (
    VectorStore, VectorPoint, VectorSearchRequest, CollectionConfig,
)
from ai_platform_core.interfaces.embedding_provider import EmbeddingProvider, EmbeddingConfig
from ai_platform_core.knowledge.chunking.chunker import DocumentChunker, ChunkStrategy
from ai_platform_core.knowledge.parsing.parser_registry import ParserRegistry
from ai_platform_core.knowledge.normalization.normalizer import ContentNormalizer
from ai_platform_core.interfaces.storage import StorageClient
from ai_platform_runtime.api.dependencies.database import get_pool

logger = structlog.get_logger()


class KnowledgeService:
    def __init__(
        self,
        vector_store: VectorStore,
        embedding_provider: EmbeddingProvider,
        storage: StorageClient,
        embedding_model: str = "nomic-embed-text",
        embedding_dimensions: int = 768,
    ):
        self._vector_store = vector_store
        self._embedding = embedding_provider
        self._storage = storage
        self._embedding_model = embedding_model
        self._embedding_dimensions = embedding_dimensions
        self._parser = ParserRegistry()
        self._normalizer = ContentNormalizer()

    async def create_knowledge_base(
        self,
        tenant_id: str,
        product_id: str,
        name: str,
        description: str | None = None,
        chunk_strategy: str = "recursive",
        chunk_size: int = 512,
        chunk_overlap: int = 50,
    ) -> dict[str, Any]:
        pool = get_pool()
        collection_name = f"kb_{tenant_id[:8]}_{uuid.uuid4().hex[:8]}"

        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO knowledge.knowledge_bases
                    (tenant_id, product_id, name, description, collection_name,
                     embedding_model, embedding_dimensions, chunk_strategy,
                     chunk_size, chunk_overlap)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
                RETURNING *
                """,
                uuid.UUID(tenant_id), uuid.UUID(product_id), name, description,
                collection_name, self._embedding_model, self._embedding_dimensions,
                chunk_strategy, chunk_size, chunk_overlap,
            )

        # Create Qdrant collection
        await self._vector_store.create_collection(CollectionConfig(
            name=collection_name,
            vector_size=self._embedding_dimensions,
            distance="Cosine",
            payload_indexes=["tenant_id", "product_id", "knowledge_base_id", "document_id"],
        ))

        await logger.ainfo("knowledge_base_created", kb_id=str(row["id"]), collection=collection_name)
        return _row_to_dict(row)

    async def list_knowledge_bases(
        self, tenant_id: str, product_id: str
    ) -> list[dict[str, Any]]:
        pool = get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT * FROM knowledge.knowledge_bases
                WHERE tenant_id = $1 AND product_id = $2 AND status = 'active'
                ORDER BY created_at DESC
                """,
                uuid.UUID(tenant_id), uuid.UUID(product_id),
            )
        return [_row_to_dict(r) for r in rows]

    async def get_knowledge_base(self, kb_id: str, tenant_id: str) -> dict[str, Any] | None:
        pool = get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM knowledge.knowledge_bases WHERE id = $1 AND tenant_id = $2",
                uuid.UUID(kb_id), uuid.UUID(tenant_id),
            )
        return _row_to_dict(row) if row else None

    async def add_document(
        self,
        kb_id: str,
        tenant_id: str,
        product_id: str,
        user_id: str,
        filename: str,
        content_type: str,
        file_data: bytes,
    ) -> dict[str, Any]:
        """Upload, parse, chunk, embed, and index a document into the knowledge base."""
        kb = await self.get_knowledge_base(kb_id, tenant_id)
        if not kb:
            raise ValueError("Knowledge base not found")

        pool = get_pool()

        # Store the file
        storage_key = f"{tenant_id}/kb/{kb_id}/{uuid.uuid4().hex}{_ext(filename)}"
        await self._storage.put(storage_key, file_data, content_type=content_type)

        # Create document record
        import os
        async with pool.acquire() as conn:
            doc_row = await conn.fetchrow(
                """
                INSERT INTO documents.documents
                    (tenant_id, product_id, user_id, filename, original_filename,
                     content_type, file_size, storage_key, doc_type,
                     knowledge_base_id, status)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, 'knowledge', $9, 'processing')
                RETURNING *
                """,
                uuid.UUID(tenant_id), uuid.UUID(product_id), user_id,
                os.path.basename(storage_key), filename, content_type,
                len(file_data), storage_key, uuid.UUID(kb_id),
            )
            doc_id = str(doc_row["id"])

            # Link to knowledge base
            await conn.execute(
                """
                INSERT INTO knowledge.knowledge_documents (knowledge_base_id, document_id, status)
                VALUES ($1, $2, 'processing')
                """,
                uuid.UUID(kb_id), uuid.UUID(doc_id),
            )

        # Parse
        import tempfile
        fd, tmp_path = tempfile.mkstemp(suffix=_ext(filename))
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(file_data)

            parsed = await self._parser.parse(tmp_path, filename)
            parsed = self._normalizer.normalize(parsed)
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

        # Chunk
        chunker = DocumentChunker(
            strategy=ChunkStrategy(kb["chunk_strategy"]),
            chunk_size=kb["chunk_size"],
            chunk_overlap=kb["chunk_overlap"],
        )
        chunks = chunker.chunk(parsed, document_id=doc_id)

        if not chunks:
            await self._update_doc_status(pool, doc_id, kb_id, "indexed", 0)
            return _row_to_dict(doc_row)

        # Embed in batches
        embed_config = EmbeddingConfig(
            model=self._embedding_model,
            dimensions=self._embedding_dimensions,
            batch_size=32,
        )
        texts = [c.content for c in chunks]
        embed_result = await self._embedding.embed(texts, embed_config)

        # Build vector points
        points: list[VectorPoint] = []
        for i, (chunk, embedding) in enumerate(zip(chunks, embed_result.embeddings)):
            point_id = str(uuid.uuid4())
            points.append(VectorPoint(
                id=point_id,
                vector=embedding,
                payload={
                    "tenant_id": tenant_id,
                    "product_id": product_id,
                    "knowledge_base_id": kb_id,
                    "document_id": doc_id,
                    "chunk_index": chunk.index,
                    "content": chunk.content,
                    "page_number": chunk.page_number,
                    "section_title": chunk.section_title,
                    "document_name": filename,
                    "embedding_model": self._embedding_model,
                },
            ))

            # Save chunk record
            async with pool.acquire() as conn:
                await conn.execute(
                    """
                    INSERT INTO documents.document_chunks
                        (document_id, chunk_index, content, token_count, page_number,
                         embedding_model, embedding_dimensions, vector_id, metadata)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9::jsonb)
                    """,
                    uuid.UUID(doc_id), chunk.index, chunk.content,
                    chunk.token_count, chunk.page_number,
                    self._embedding_model, self._embedding_dimensions, point_id,
                    json.dumps({"section_title": chunk.section_title}),
                )

        # Upsert to Qdrant
        await self._vector_store.upsert(kb["collection_name"], points)

        # Update statuses
        await self._update_doc_status(pool, doc_id, kb_id, "indexed", len(chunks))

        await logger.ainfo(
            "document_indexed",
            kb_id=kb_id, doc_id=doc_id,
            chunks=len(chunks), collection=kb["collection_name"],
        )

        result = _row_to_dict(doc_row)
        result["chunk_count"] = len(chunks)
        result["status"] = "indexed"
        return result

    async def search(
        self,
        kb_id: str,
        tenant_id: str,
        query: str,
        top_k: int = 5,
        score_threshold: float = 0.3,
    ) -> list[dict[str, Any]]:
        """Search a knowledge base using vector similarity."""
        kb = await self.get_knowledge_base(kb_id, tenant_id)
        if not kb:
            raise ValueError("Knowledge base not found")

        # Embed the query
        embed_config = EmbeddingConfig(
            model=self._embedding_model,
            dimensions=self._embedding_dimensions,
        )
        query_vector = await self._embedding.embed_single(query, embed_config)

        # Search Qdrant with tenant isolation
        results = await self._vector_store.search(
            collection=kb["collection_name"],
            request=VectorSearchRequest(
                query_vector=query_vector,
                limit=top_k,
                score_threshold=score_threshold,
                filters={
                    "tenant_id": tenant_id,
                    "knowledge_base_id": kb_id,
                },
            ),
        )

        return [
            {
                "chunk_id": r.id,
                "score": round(r.score, 4),
                "content": r.payload.get("content", ""),
                "document_id": r.payload.get("document_id"),
                "document_name": r.payload.get("document_name"),
                "page_number": r.payload.get("page_number"),
                "section_title": r.payload.get("section_title"),
            }
            for r in results
        ]

    async def delete_knowledge_base(self, kb_id: str, tenant_id: str) -> bool:
        kb = await self.get_knowledge_base(kb_id, tenant_id)
        if not kb:
            return False

        pool = get_pool()

        # Delete Qdrant collection
        try:
            await self._vector_store.delete_collection(kb["collection_name"])
        except Exception:
            pass

        # Soft-delete in DB
        async with pool.acquire() as conn:
            await conn.execute(
                "UPDATE knowledge.knowledge_bases SET status = 'deleted' WHERE id = $1",
                uuid.UUID(kb_id),
            )
        return True

    async def _update_doc_status(
        self, pool, doc_id: str, kb_id: str, status: str, chunk_count: int
    ) -> None:
        async with pool.acquire() as conn:
            await conn.execute(
                "UPDATE documents.documents SET status = $2, updated_at = NOW() WHERE id = $1",
                uuid.UUID(doc_id), status,
            )
            await conn.execute(
                """
                UPDATE knowledge.knowledge_documents
                SET status = $3, chunk_count = $4, indexed_at = NOW()
                WHERE knowledge_base_id = $1 AND document_id = $2
                """,
                uuid.UUID(kb_id), uuid.UUID(doc_id), status, chunk_count,
            )
            await conn.execute(
                """
                UPDATE knowledge.knowledge_bases
                SET document_count = document_count + 1,
                    total_chunks = total_chunks + $2,
                    updated_at = NOW()
                WHERE id = $1
                """,
                uuid.UUID(kb_id), chunk_count,
            )


def _ext(filename: str) -> str:
    import os
    return os.path.splitext(filename)[1]


def _row_to_dict(row) -> dict[str, Any]:
    if row is None:
        return {}
    result = {}
    for key, val in dict(row).items():
        if isinstance(val, uuid.UUID):
            result[key] = str(val)
        elif hasattr(val, "isoformat"):
            result[key] = val.isoformat()
        else:
            result[key] = val
    return result
