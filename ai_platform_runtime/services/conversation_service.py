"""Conversation management service."""
from typing import Any
from ai_platform_runtime.repositories.conversation_repo import ConversationRepository


class ConversationService:
    def __init__(self, repo: ConversationRepository):
        self._repo = repo

    async def create_conversation(
        self,
        tenant_id: str,
        product_id: str,
        user_id: str,
        title: str | None = None,
        agent_id: str | None = None,
        mode: str = "general",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return await self._repo.create(
            tenant_id=tenant_id,
            product_id=product_id,
            user_id=user_id,
            title=title,
            agent_id=agent_id,
            mode=mode,
            metadata=metadata,
        )

    async def get_conversation(
        self, conversation_id: str, tenant_id: str, user_id: str
    ) -> dict[str, Any] | None:
        return await self._repo.get_by_id(conversation_id, tenant_id, user_id)

    async def list_conversations(
        self, tenant_id: str, user_id: str, page: int = 1, page_size: int = 20
    ) -> dict[str, Any]:
        items, total = await self._repo.list_for_user(tenant_id, user_id, page, page_size)
        return {
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    async def delete_conversation(
        self, conversation_id: str, tenant_id: str, user_id: str
    ) -> bool:
        return await self._repo.delete(conversation_id, tenant_id, user_id)

    async def list_messages(
        self,
        conversation_id: str,
        tenant_id: str,
        user_id: str,
        limit: int = 50,
        before: str | None = None,
    ) -> list[dict[str, Any]]:
        # Verify conversation ownership
        conv = await self._repo.get_by_id(conversation_id, tenant_id, user_id)
        if not conv:
            return []
        from ai_platform_runtime.api.dependencies.database import get_pool
        from ai_platform_runtime.repositories.message_repo import MessageRepository
        msg_repo = MessageRepository(get_pool())
        return await msg_repo.list_for_conversation(
            conversation_id, tenant_id, limit, before
        )
