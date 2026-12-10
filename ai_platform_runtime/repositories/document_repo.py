"""Document repository — PostgreSQL access for documents and jobs."""
import json
import uuid
import asyncpg
from typing import Any


class DocumentRepository:
    def __init__(self, pool: asyncpg.Pool):
        self._pool = pool

    async def create_document(
        self,
        tenant_id: str,
        product_id: str,
        user_id: str,
        filename: str,
        original_filename: str,
        content_type: str,
        file_size: int,
        storage_key: str,
        doc_type: str = "attachment",
        conversation_id: str | None = None,
        knowledge_base_id: str | None = None,
    ) -> dict[str, Any]:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO documents.documents
                    (tenant_id, product_id, user_id, filename, original_filename,
                     content_type, file_size, storage_key, doc_type,
                     conversation_id, knowledge_base_id, status)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, 'uploaded')
                RETURNING *
                """,
                uuid.UUID(tenant_id), uuid.UUID(product_id), user_id,
                filename, original_filename, content_type, file_size, storage_key,
                doc_type,
                uuid.UUID(conversation_id) if conversation_id else None,
                uuid.UUID(knowledge_base_id) if knowledge_base_id else None,
            )
            return _row_to_dict(row)

    async def get_document(self, doc_id: str, tenant_id: str) -> dict[str, Any] | None:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM documents.documents WHERE id = $1 AND tenant_id = $2",
                uuid.UUID(doc_id), uuid.UUID(tenant_id),
            )
            return _row_to_dict(row) if row else None

    async def update_status(self, doc_id: str, status: str) -> None:
        async with self._pool.acquire() as conn:
            await conn.execute(
                "UPDATE documents.documents SET status = $2, updated_at = NOW() WHERE id = $1",
                uuid.UUID(doc_id), status,
            )

    async def list_by_conversation(self, conversation_id: str, tenant_id: str) -> list[dict[str, Any]]:
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT * FROM documents.documents
                WHERE conversation_id = $1 AND tenant_id = $2
                ORDER BY created_at DESC
                """,
                uuid.UUID(conversation_id), uuid.UUID(tenant_id),
            )
            return [_row_to_dict(r) for r in rows]

    async def save_sections(
        self, doc_id: str, sections: list[dict[str, Any]]
    ) -> None:
        async with self._pool.acquire() as conn:
            # Clear existing sections
            await conn.execute(
                "DELETE FROM documents.document_sections WHERE document_id = $1",
                uuid.UUID(doc_id),
            )
            for s in sections:
                await conn.execute(
                    """
                    INSERT INTO documents.document_sections
                        (document_id, section_index, title, content, page_number,
                         section_type, metadata)
                    VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb)
                    """,
                    uuid.UUID(doc_id), s["index"], s.get("title"),
                    s["content"], s.get("page_number"),
                    s.get("section_type", "text"),
                    json.dumps(s.get("metadata", {})),
                )

    async def get_sections(self, doc_id: str) -> list[dict[str, Any]]:
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT * FROM documents.document_sections
                WHERE document_id = $1 ORDER BY section_index
                """,
                uuid.UUID(doc_id),
            )
            return [_row_to_dict(r) for r in rows]

    async def create_job(
        self,
        tenant_id: str,
        product_id: str,
        user_id: str,
        document_id: str,
        job_type: str,
        conversation_id: str | None = None,
    ) -> dict[str, Any]:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO documents.document_jobs
                    (tenant_id, product_id, user_id, document_id, job_type,
                     conversation_id, status, current_stage)
                VALUES ($1, $2, $3, $4, $5, $6, 'queued', 'extraction')
                RETURNING *
                """,
                uuid.UUID(tenant_id), uuid.UUID(product_id), user_id,
                uuid.UUID(document_id), job_type,
                uuid.UUID(conversation_id) if conversation_id else None,
            )
            return _row_to_dict(row)

    async def update_job(self, job_id: str, status: str, stage: str | None = None,
                         error: str | None = None) -> None:
        async with self._pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE documents.document_jobs
                SET status = $2::varchar,
                    current_stage = COALESCE($3::varchar, current_stage),
                    error_details = CASE WHEN $4::text IS NOT NULL THEN jsonb_build_object('error', $4::text) ELSE error_details END,
                    updated_at = NOW(),
                    completed_at = CASE WHEN $2::varchar IN ('ready', 'indexed', 'failed') THEN NOW() ELSE completed_at END,
                    started_at = CASE WHEN started_at IS NULL AND $2::varchar != 'queued' THEN NOW() ELSE started_at END
                WHERE id = $1
                """,
                uuid.UUID(job_id), status, stage, error,
            )

    async def get_job(self, job_id: str) -> dict[str, Any] | None:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM documents.document_jobs WHERE id = $1",
                uuid.UUID(job_id),
            )
            return _row_to_dict(row) if row else None

    async def delete_document(self, doc_id: str, tenant_id: str) -> bool:
        async with self._pool.acquire() as conn:
            result = await conn.execute(
                "DELETE FROM documents.documents WHERE id = $1 AND tenant_id = $2",
                uuid.UUID(doc_id), uuid.UUID(tenant_id),
            )
            return result.split()[-1] != "0"


def _row_to_dict(row: asyncpg.Record | None) -> dict[str, Any]:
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
