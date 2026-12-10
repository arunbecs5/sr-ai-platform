"""Message repository — async PostgreSQL access via asyncpg."""
import json as _json
import uuid
import asyncpg
from typing import Any


class MessageRepository:
    def __init__(self, pool: asyncpg.Pool):
        self._pool = pool

    async def create(
        self,
        conversation_id: str,
        tenant_id: str,
        role: str,
        content: str,
        agent_id: str | None = None,
        model: str | None = None,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        citations: list[dict] | None = None,
        tool_calls: list[dict] | None = None,
        attachments: list[dict] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO chat.messages
                    (conversation_id, tenant_id, role, content, agent_id, model,
                     prompt_tokens, completion_tokens, citations, tool_calls,
                     attachments, metadata)
                VALUES ($1, $2, $3, $4, $5, $6,
                        $7, $8, $9::jsonb, $10::jsonb, $11::jsonb, $12::jsonb)
                RETURNING id, conversation_id, tenant_id, role, content, agent_id,
                    model, prompt_tokens, completion_tokens, citations, tool_calls,
                    attachments, metadata, created_at
                """,
                uuid.UUID(conversation_id),
                uuid.UUID(tenant_id),
                role,
                content,
                uuid.UUID(agent_id) if agent_id else None,
                model,
                prompt_tokens,
                completion_tokens,
                _json.dumps(citations) if citations else None,
                _json.dumps(tool_calls) if tool_calls else None,
                _json.dumps(attachments) if attachments else None,
                _json.dumps(metadata or {}),
            )
            return _row_to_dict(row)

    async def list_for_conversation(
        self,
        conversation_id: str,
        tenant_id: str,
        limit: int = 50,
        before: str | None = None,
    ) -> list[dict[str, Any]]:
        async with self._pool.acquire() as conn:
            if before:
                rows = await conn.fetch(
                    """
                    SELECT id, conversation_id, tenant_id, role, content, agent_id,
                        model, prompt_tokens, completion_tokens, citations, tool_calls,
                        attachments, metadata, created_at
                    FROM chat.messages
                    WHERE conversation_id = $1 AND tenant_id = $2
                        AND created_at < (SELECT created_at FROM chat.messages WHERE id = $3)
                    ORDER BY created_at DESC
                    LIMIT $4
                    """,
                    uuid.UUID(conversation_id), uuid.UUID(tenant_id),
                    uuid.UUID(before), limit,
                )
            else:
                rows = await conn.fetch(
                    """
                    SELECT id, conversation_id, tenant_id, role, content, agent_id,
                        model, prompt_tokens, completion_tokens, citations, tool_calls,
                        attachments, metadata, created_at
                    FROM chat.messages
                    WHERE conversation_id = $1 AND tenant_id = $2
                    ORDER BY created_at ASC
                    LIMIT $3
                    """,
                    uuid.UUID(conversation_id), uuid.UUID(tenant_id), limit,
                )
            return [_row_to_dict(r) for r in rows]

    async def get_history(
        self, conversation_id: str, tenant_id: str, limit: int = 20
    ) -> list[dict[str, Any]]:
        """Get recent messages for LLM context building."""
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT role, content FROM chat.messages
                WHERE conversation_id = $1 AND tenant_id = $2
                ORDER BY created_at DESC
                LIMIT $3
                """,
                uuid.UUID(conversation_id), uuid.UUID(tenant_id), limit,
            )
            return [dict(r) for r in reversed(rows)]


def _row_to_dict(row: asyncpg.Record | None) -> dict[str, Any]:
    if row is None:
        return {}
    result = {}
    for key, val in dict(row).items():
        if isinstance(val, uuid.UUID):
            result[key] = str(val)
        elif hasattr(val, "isoformat"):
            result[key] = val.isoformat()
        elif isinstance(val, (bytes, memoryview)):
            result[key] = str(val)
        else:
            result[key] = val
    return result
