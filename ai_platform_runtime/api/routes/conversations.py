"""Conversation and chat API endpoints."""
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from typing import Any

from ai_platform_runtime.api.middleware.auth import AuthContext, get_auth_context
from ai_platform_runtime.services.conversation_service import ConversationService
from ai_platform_runtime.services.chat_service import ChatService

router = APIRouter(prefix="/chat", tags=["chat"])


# --- Request/Response Schemas ---

class CreateConversationRequest(BaseModel):
    title: str | None = None
    agent_id: str | None = None
    mode: str = Field(default="general", pattern="^(general|attachment_qa|knowledge_qa|combined)$")
    metadata: dict[str, Any] = Field(default_factory=dict)


class ConversationResponse(BaseModel):
    id: str
    title: str | None
    agent_id: str | None
    mode: str
    status: str
    message_count: int
    total_prompt_tokens: int
    total_completion_tokens: int
    last_message_at: str | None
    created_at: str
    updated_at: str


class SendMessageRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=32000)
    attachments: list[str] | None = None
    stream: bool = True


class MessageResponse(BaseModel):
    id: str
    conversation_id: str
    role: str
    content: str
    model: str | None
    prompt_tokens: int
    completion_tokens: int
    citations: list[dict[str, Any]] | None
    created_at: str


class ConversationListResponse(BaseModel):
    items: list[ConversationResponse]
    total: int
    page: int
    page_size: int


# --- Dependencies ---

def get_conversation_service() -> ConversationService:
    from ai_platform_runtime.api.dependencies.database import get_pool
    from ai_platform_runtime.repositories.conversation_repo import ConversationRepository
    pool = get_pool()
    repo = ConversationRepository(pool)
    return ConversationService(repo)


def get_chat_service() -> ChatService:
    from ai_platform_runtime.api.dependencies.database import get_pool
    from ai_platform_runtime.repositories.conversation_repo import ConversationRepository
    from ai_platform_runtime.repositories.message_repo import MessageRepository
    from ai_platform_runtime.repositories.document_repo import DocumentRepository
    from ai_platform_runtime.services.llm_gateway import LLMGateway
    from ai_platform_runtime.services.agent_registry import AgentRegistry
    from ai_platform_runtime.services.document_service import DocumentService
    from ai_platform_runtime.infrastructure.storage.local_storage import LocalStorageClient
    from ai_platform_runtime.config.settings import get_settings
    settings = get_settings()
    pool = get_pool()
    conv_repo = ConversationRepository(pool)
    msg_repo = MessageRepository(pool)
    llm = LLMGateway()
    agent_reg = AgentRegistry(pool, llm.get_provider())
    doc_repo = DocumentRepository(pool)
    storage = LocalStorageClient(settings.storage.local_base_path)
    doc_service = DocumentService(doc_repo, storage)
    return ChatService(conv_repo, msg_repo, llm, agent_reg, doc_service)


# --- Routes ---

@router.post("/conversations", status_code=201)
async def create_conversation(
    body: CreateConversationRequest,
    auth: AuthContext = Depends(get_auth_context),
    service: ConversationService = Depends(get_conversation_service),
) -> ConversationResponse:
    conv = await service.create_conversation(
        tenant_id=auth.tenant_id,
        product_id=auth.product_id,
        user_id=auth.user_id,
        title=body.title,
        agent_id=body.agent_id,
        mode=body.mode,
        metadata=body.metadata,
    )
    return ConversationResponse(**conv)


@router.get("/conversations")
async def list_conversations(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    auth: AuthContext = Depends(get_auth_context),
    service: ConversationService = Depends(get_conversation_service),
) -> ConversationListResponse:
    result = await service.list_conversations(
        tenant_id=auth.tenant_id,
        user_id=auth.user_id,
        page=page,
        page_size=page_size,
    )
    return ConversationListResponse(**result)


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: str,
    auth: AuthContext = Depends(get_auth_context),
    service: ConversationService = Depends(get_conversation_service),
) -> ConversationResponse:
    conv = await service.get_conversation(
        conversation_id=conversation_id,
        tenant_id=auth.tenant_id,
        user_id=auth.user_id,
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return ConversationResponse(**conv)


@router.delete("/conversations/{conversation_id}", status_code=204)
async def delete_conversation(
    conversation_id: str,
    auth: AuthContext = Depends(get_auth_context),
    service: ConversationService = Depends(get_conversation_service),
) -> None:
    deleted = await service.delete_conversation(
        conversation_id=conversation_id,
        tenant_id=auth.tenant_id,
        user_id=auth.user_id,
    )
    if not deleted:
        raise HTTPException(status_code=404, detail="Conversation not found")


@router.post("/conversations/{conversation_id}/messages")
async def send_message(
    conversation_id: str,
    body: SendMessageRequest,
    auth: AuthContext = Depends(get_auth_context),
    chat: ChatService = Depends(get_chat_service),
):
    """Send a message and get AI response. Streams by default via SSE."""
    if body.stream:
        async def event_stream():
            async for chunk in chat.stream_response(
                conversation_id=conversation_id,
                tenant_id=auth.tenant_id,
                product_id=auth.product_id,
                user_id=auth.user_id,
                content=body.content,
            ):
                yield f"data: {chunk}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(
            event_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    result = await chat.generate_response(
        conversation_id=conversation_id,
        tenant_id=auth.tenant_id,
        product_id=auth.product_id,
        user_id=auth.user_id,
        content=body.content,
    )
    return MessageResponse(**result)


@router.get("/conversations/{conversation_id}/messages")
async def list_messages(
    conversation_id: str,
    limit: int = Query(50, ge=1, le=200),
    before: str | None = None,
    auth: AuthContext = Depends(get_auth_context),
    service: ConversationService = Depends(get_conversation_service),
) -> list[MessageResponse]:
    messages = await service.list_messages(
        conversation_id=conversation_id,
        tenant_id=auth.tenant_id,
        user_id=auth.user_id,
        limit=limit,
        before=before,
    )
    return [MessageResponse(**m) for m in messages]
