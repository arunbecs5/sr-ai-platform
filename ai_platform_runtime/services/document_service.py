"""Document service — handles upload, parsing, and attachment Q&A content."""
import os
import hashlib
import uuid
import structlog
from typing import Any

from ai_platform_core.interfaces.storage import StorageClient
from ai_platform_core.knowledge.parsing.parser_registry import ParserRegistry
from ai_platform_core.knowledge.normalization.normalizer import ContentNormalizer
from ai_platform_runtime.repositories.document_repo import DocumentRepository

logger = structlog.get_logger()


class DocumentService:
    def __init__(
        self,
        doc_repo: DocumentRepository,
        storage: StorageClient,
    ):
        self._repo = doc_repo
        self._storage = storage
        self._parser_registry = ParserRegistry()
        self._normalizer = ContentNormalizer()

    async def upload_and_process(
        self,
        tenant_id: str,
        product_id: str,
        user_id: str,
        filename: str,
        content_type: str,
        file_data: bytes,
        conversation_id: str | None = None,
        doc_type: str = "attachment",
    ) -> dict[str, Any]:
        """Upload a file, parse it synchronously for attachments, return document with sections."""
        # Validate
        errors = ParserRegistry.validate_file(filename, len(file_data), content_type)
        if errors:
            raise ValueError("; ".join(errors))

        # Generate storage key
        file_hash = hashlib.sha256(file_data).hexdigest()[:16]
        ext = os.path.splitext(filename)[1]
        storage_filename = f"{uuid.uuid4().hex}{ext}"
        storage_key = f"{tenant_id}/documents/{storage_filename}"

        # Store the file
        await self._storage.put(storage_key, file_data, content_type=content_type)

        # Create document record
        doc = await self._repo.create_document(
            tenant_id=tenant_id,
            product_id=product_id,
            user_id=user_id,
            filename=storage_filename,
            original_filename=filename,
            content_type=content_type,
            file_size=len(file_data),
            storage_key=storage_key,
            doc_type=doc_type,
            conversation_id=conversation_id,
        )

        doc_id = doc["id"]

        # Create processing job
        job = await self._repo.create_job(
            tenant_id=tenant_id,
            product_id=product_id,
            user_id=user_id,
            document_id=doc_id,
            job_type=doc_type,
            conversation_id=conversation_id,
        )

        # For attachments: parse synchronously (small files, needed immediately)
        # For knowledge base: would queue to workers (Phase 5)
        if doc_type == "attachment":
            try:
                await self._process_attachment(doc_id, job["id"], storage_key, filename)
            except Exception as e:
                await logger.aerror("attachment_processing_failed", doc_id=doc_id, error=str(e))
                await self._repo.update_job(job["id"], "failed", error=str(e))
                await self._repo.update_status(doc_id, "failed")
                raise

        # Return document with job info
        doc = await self._repo.get_document(doc_id, tenant_id)
        doc["job_id"] = job["id"]
        doc["job_status"] = "ready" if doc_type == "attachment" else "queued"
        return doc

    async def _process_attachment(
        self, doc_id: str, job_id: str, storage_key: str, filename: str
    ) -> None:
        """Parse and normalize a document for immediate attachment Q&A use."""
        # Update job status
        await self._repo.update_job(job_id, "extracting", "extraction")

        # Get file from storage and write to temp file for parsers
        import tempfile
        file_data = await self._storage.get(storage_key)
        ext = os.path.splitext(filename)[1]
        fd, tmp_path = tempfile.mkstemp(suffix=ext)

        try:
            with os.fdopen(fd, "wb") as f:
                f.write(file_data)

            # Parse
            parsed = await self._parser_registry.parse(tmp_path, filename)

            # Normalize
            await self._repo.update_job(job_id, "normalizing", "normalization")
            parsed = self._normalizer.normalize(parsed)

            # Save sections
            sections = [
                {
                    "index": s.index,
                    "content": s.content,
                    "title": s.title,
                    "page_number": s.page_number,
                    "section_type": s.section_type.value,
                    "metadata": s.metadata,
                }
                for s in parsed.sections
            ]
            await self._repo.save_sections(doc_id, sections)

            # Update statuses
            await self._repo.update_status(doc_id, "ready")
            await self._repo.update_job(job_id, "ready", "completed")

            if parsed.page_count:
                async with self._repo._pool.acquire() as conn:
                    await conn.execute(
                        "UPDATE documents.documents SET page_count = $2 WHERE id = $1",
                        uuid.UUID(doc_id), parsed.page_count,
                    )

            await logger.ainfo(
                "attachment_processed",
                doc_id=doc_id,
                sections=len(sections),
                pages=parsed.page_count,
            )
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    async def get_document(self, doc_id: str, tenant_id: str) -> dict[str, Any] | None:
        return await self._repo.get_document(doc_id, tenant_id)

    async def get_document_sections(self, doc_id: str) -> list[dict[str, Any]]:
        return await self._repo.get_sections(doc_id)

    async def get_attachment_context(
        self, conversation_id: str, tenant_id: str
    ) -> list[dict[str, Any]]:
        """Get parsed content from all attachments in a conversation for Q&A."""
        docs = await self._repo.list_by_conversation(conversation_id, tenant_id)
        context = []
        for doc in docs:
            if doc.get("status") != "ready":
                continue
            sections = await self._repo.get_sections(doc["id"])
            for section in sections:
                context.append({
                    "document_id": doc["id"],
                    "filename": doc["original_filename"],
                    "content": section.get("content", ""),
                    "page_number": section.get("page_number"),
                    "section_type": section.get("section_type"),
                    "title": section.get("title"),
                })
        return context

    async def delete_document(self, doc_id: str, tenant_id: str) -> bool:
        doc = await self._repo.get_document(doc_id, tenant_id)
        if not doc:
            return False
        # Delete from storage
        try:
            await self._storage.delete(doc["storage_key"])
        except Exception:
            pass
        return await self._repo.delete_document(doc_id, tenant_id)

    async def list_by_conversation(
        self, conversation_id: str, tenant_id: str
    ) -> list[dict[str, Any]]:
        return await self._repo.list_by_conversation(conversation_id, tenant_id)
