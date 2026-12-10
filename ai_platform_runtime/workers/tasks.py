"""Celery tasks for async document processing pipeline."""
import os
import json
import uuid
import tempfile
import asyncio
import structlog
from typing import Any

from ai_platform_runtime.workers.celery_app import app

logger = structlog.get_logger()


def _run_async(coro):
    """Run async code from sync Celery task."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def _get_db_pool():
    """Create a temporary asyncpg pool for worker tasks."""
    import asyncpg
    host = os.environ.get("DB_HOST", "postgres")
    port = int(os.environ.get("DB_PORT", "5432"))
    name = os.environ.get("DB_NAME", "ai_platform")
    user = os.environ.get("DB_USER", "ai_platform")
    password = os.environ.get("DB_PASSWORD", "ai_platform_dev")
    dsn = f"postgresql://{user}:{password}@{host}:{port}/{name}"

    async def create():
        return await asyncpg.create_pool(dsn=dsn, min_size=1, max_size=3)
    return _run_async(create())


@app.task(bind=True, name="ai_platform_runtime.workers.tasks.process_knowledge_doc",
          queue="document.extract", max_retries=3)
def process_knowledge_doc(self, kb_id: str, doc_id: str, tenant_id: str,
                           product_id: str, storage_key: str, filename: str,
                           content_type: str):
    """Full pipeline: parse → chunk → embed → index a document into a knowledge base."""
    _run_async(_async_process_knowledge_doc(
        self, kb_id, doc_id, tenant_id, product_id, storage_key, filename, content_type
    ))


async def _async_process_knowledge_doc(task, kb_id, doc_id, tenant_id, product_id,
                                        storage_key, filename, content_type):
    from ai_platform_core.knowledge.parsing.parser_registry import ParserRegistry
    from ai_platform_core.knowledge.normalization.normalizer import ContentNormalizer
    from ai_platform_core.knowledge.chunking.chunker import DocumentChunker, ChunkStrategy
    from ai_platform_core.embeddings.providers.ollama_embedding import OllamaEmbeddingProvider
    from ai_platform_core.interfaces.embedding_provider import EmbeddingConfig
    from ai_platform_core.interfaces.vector_store import VectorPoint
    from ai_platform_runtime.infrastructure.qdrant.qdrant_store import QdrantVectorStore
    from ai_platform_runtime.infrastructure.storage.local_storage import LocalStorageClient
    import asyncpg

    storage_base = os.environ.get("STORAGE_LOCAL_BASE_PATH", "/data/storage")
    ollama_url = os.environ.get("LLM_OLLAMA_BASE_URL", "http://ollama:11434")
    qdrant_host = os.environ.get("QDRANT_HOST", "qdrant")
    embedding_model = os.environ.get("EMBEDDING_DEFAULT_MODEL", "nomic-embed-text")
    embedding_dims = int(os.environ.get("EMBEDDING_DIMENSIONS", "768"))

    db_dsn = (
        f"postgresql://{os.environ.get('DB_USER', 'ai_platform')}:"
        f"{os.environ.get('DB_PASSWORD', 'ai_platform_dev')}@"
        f"{os.environ.get('DB_HOST', 'postgres')}:{os.environ.get('DB_PORT', '5432')}/"
        f"{os.environ.get('DB_NAME', 'ai_platform')}"
    )

    pool = await asyncpg.create_pool(dsn=db_dsn, min_size=1, max_size=3)
    storage = LocalStorageClient(storage_base)
    parser_registry = ParserRegistry()
    normalizer = ContentNormalizer()
    embedding = OllamaEmbeddingProvider(base_url=ollama_url)
    vector_store = QdrantVectorStore(host=qdrant_host, port=6333)

    try:
        # Update status
        await _update_job_status(pool, doc_id, "extracting")

        # Get KB config
        async with pool.acquire() as conn:
            kb_row = await conn.fetchrow(
                "SELECT * FROM knowledge.knowledge_bases WHERE id = $1",
                uuid.UUID(kb_id),
            )
        if not kb_row:
            raise ValueError(f"Knowledge base {kb_id} not found")

        # Get file and parse
        file_data = await storage.get(storage_key)
        ext = os.path.splitext(filename)[1]
        fd, tmp_path = tempfile.mkstemp(suffix=ext)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(file_data)
            parsed = await parser_registry.parse(tmp_path, filename)
            parsed = normalizer.normalize(parsed)
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

        # Chunk
        await _update_job_status(pool, doc_id, "chunking")
        chunker = DocumentChunker(
            strategy=ChunkStrategy(kb_row["chunk_strategy"]),
            chunk_size=kb_row["chunk_size"],
            chunk_overlap=kb_row["chunk_overlap"],
        )
        chunks = chunker.chunk(parsed, document_id=doc_id)

        if not chunks:
            await _update_doc_final(pool, doc_id, kb_id, "indexed", 0)
            return

        # Embed
        await _update_job_status(pool, doc_id, "embedding")
        embed_config = EmbeddingConfig(
            model=embedding_model, dimensions=embedding_dims, batch_size=32,
        )
        texts = [c.content for c in chunks]
        embed_result = await embedding.embed(texts, embed_config)

        # Index
        await _update_job_status(pool, doc_id, "indexing")
        points: list[VectorPoint] = []
        for chunk, emb in zip(chunks, embed_result.embeddings):
            point_id = str(uuid.uuid4())
            points.append(VectorPoint(
                id=point_id,
                vector=emb,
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
                    "embedding_model": embedding_model,
                },
            ))

            async with pool.acquire() as conn:
                await conn.execute(
                    """
                    INSERT INTO documents.document_chunks
                        (document_id, chunk_index, content, token_count, page_number,
                         embedding_model, embedding_dimensions, vector_id)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                    """,
                    uuid.UUID(doc_id), chunk.index, chunk.content,
                    chunk.token_count, chunk.page_number,
                    embedding_model, embedding_dims, point_id,
                )

        await vector_store.upsert(kb_row["collection_name"], points)

        # Finalize
        await _update_doc_final(pool, doc_id, kb_id, "indexed", len(chunks))

        await logger.ainfo(
            "worker_document_indexed",
            kb_id=kb_id, doc_id=doc_id, chunks=len(chunks),
        )

    except Exception as exc:
        await logger.aerror("worker_indexing_failed", doc_id=doc_id, error=str(exc))
        async with pool.acquire() as conn:
            await conn.execute(
                "UPDATE documents.documents SET status = 'failed', updated_at = NOW() WHERE id = $1",
                uuid.UUID(doc_id),
            )
        raise task.retry(exc=exc, countdown=30)
    finally:
        await pool.close()


async def _update_job_status(pool, doc_id: str, stage: str):
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE documents.documents SET status = $2::varchar, updated_at = NOW() WHERE id = $1",
            uuid.UUID(doc_id), stage,
        )


async def _update_doc_final(pool, doc_id: str, kb_id: str, status: str, chunks: int):
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE documents.documents SET status = $2::varchar, updated_at = NOW() WHERE id = $1",
            uuid.UUID(doc_id), status,
        )
        await conn.execute(
            """
            UPDATE knowledge.knowledge_documents SET status = $3::varchar, chunk_count = $4, indexed_at = NOW()
            WHERE knowledge_base_id = $1 AND document_id = $2
            """,
            uuid.UUID(kb_id), uuid.UUID(doc_id), status, chunks,
        )
        await conn.execute(
            """
            UPDATE knowledge.knowledge_bases
            SET document_count = document_count + 1, total_chunks = total_chunks + $2, updated_at = NOW()
            WHERE id = $1
            """,
            uuid.UUID(kb_id), chunks,
        )
