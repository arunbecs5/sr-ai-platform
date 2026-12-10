"""Conversation repository — async PostgreSQL access via asyncpg."""
import json as _json_mod
import uuid
import asyncpg
from typing import Any


class ConversationRepository:
    def __init__(self, pool: asyncpg.Pool):
        self._pool = pool

    async def create(
        self,
        tenant_id: str,
        product_id: str,
        user_id: str,
        title: str | None = None,
        agent_id: str | None = None,
        mode: str = "general",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO chat.conversations
                    (tenant_id, product_id, user_id, title, agent_id, mode, metadata)
                VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb)
                RETURNING id, tenant_id, product_id, user_id, title, agent_id, mode,
                    status, message_count, total_prompt_tokens, total_completion_tokens,
                    last_message_at, created_at, updated_at
                """,
                uuid.UUID(tenant_id),
                uuid.UUID(product_id),
                user_id,
                title,
                uuid.UUID(agent_id) if agent_id else None,
                mode,
                _json_mod.dumps(metadata or {}),
            )
            return _row_to_dict(row)

    async def get_by_id(
        self, conversation_id: str, tenant_id: str, user_id: str
    ) -> dict[str, Any] | None:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT id, tenant_id, product_id, user_id, title, agent_id, mode,
                    status, message_count, total_prompt_tokens, total_completion_tokens,
                    last_message_at, created_at, updated_at
                FROM chat.conversations
                WHERE id = $1 AND tenant_id = $2 AND user_id = $3
                """,
                uuid.UUID(conversation_id),
                uuid.UUID(tenant_id),
                user_id,
            )
            return _row_to_dict(row) if row else None

    async def list_for_user(
        self, tenant_id: str, user_id: str, page: int = 1, page_size: int = 20
    ) -> tuple[list[dict[str, Any]], int]:
        async with self._pool.acquire() as conn:
            offset = (page - 1) * page_size

            count = await conn.fetchval(
                """
                SELECT COUNT(*) FROM chat.conversations
                WHERE tenant_id = $1 AND user_id = $2 AND status != 'deleted'
                """,
                uuid.UUID(tenant_id), user_id,
            )

            rows = await conn.fetch(
                """
                SELECT id, tenant_id, product_id, user_id, title, agent_id, mode,
                    status, message_count, total_prompt_tokens, total_completion_tokens,
                    last_message_at, created_at, updated_at
                FROM chat.conversations
                WHERE tenant_id = $1 AND user_id = $2 AND status != 'deleted'
                ORDER BY updated_at DESC
                LIMIT $3 OFFSET $4
                """,
                uuid.UUID(tenant_id), user_id, page_size, offset,
            )
            return [_row_to_dict(r) for r in rows], count

    async def delete(self, conversation_id: str, tenant_id: str, user_id: str) -> bool:
        async with self._pool.acquire() as conn:
            result = await conn.execute(
                """
                UPDATE chat.conversations SET status = 'deleted', updated_at = NOW()
                WHERE id = $1 AND tenant_id = $2 AND user_id = $3
                    AND status != 'deleted'
                """,
                uuid.UUID(conversation_id), uuid.UUID(tenant_id), user_id,
            )
            return result.split()[-1] != "0"

    async def update_message_stats(
        self,
        conversation_id: str,
        prompt_tokens: int,
        completion_tokens: int,
    ) -> None:
        async with self._pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE chat.conversations
                SET message_count = message_count + 1,
                    total_prompt_tokens = total_prompt_tokens + $2,
                    total_completion_tokens = total_completion_tokens + $3,
                    last_message_at = NOW(),
                    updated_at = NOW()
                WHERE id = $1
                """,
                uuid.UUID(conversation_id), prompt_tokens, completion_tokens,
            )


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
