"""Chat service — orchestrates message flow through intent detection, agent resolution, and LLM streaming."""
import asyncio
import json
import structlog
from typing import Any, AsyncIterator

from ai_platform_runtime.repositories.conversation_repo import ConversationRepository
from ai_platform_runtime.repositories.message_repo import MessageRepository
from ai_platform_runtime.services.llm_gateway import LLMGateway
from ai_platform_runtime.services.agent_registry import AgentRegistry
from ai_platform_core.interfaces.llm_provider import LLMMessage, LLMConfig, LLMRole
from ai_platform_core.intelligence.intent.detector import IntentDetector, DetectedIntent
from ai_platform_core.intelligence.resolver.agent_resolver import AgentResolver, ResolvedAgent
from ai_platform_core.agents.base_agent import AgentContext

logger = structlog.get_logger()


class ChatService:
    def __init__(
        self,
        conv_repo: ConversationRepository,
        msg_repo: MessageRepository,
        llm_gateway: LLMGateway,
        agent_registry: AgentRegistry | None = None,
        document_service: Any | None = None,
    ):
        self._conv_repo = conv_repo
        self._msg_repo = msg_repo
        self._llm = llm_gateway
        self._agent_registry = agent_registry
        self._doc_service = document_service
        self._intent_detector = IntentDetector()
        self._agent_resolver = AgentResolver()

    async def stream_response(
        self,
        conversation_id: str,
        tenant_id: str,
        product_id: str,
        user_id: str,
        content: str,
    ) -> AsyncIterator[str]:
        """Full orchestrated streaming: intent -> agent -> LLM -> SSE."""
        # Parallel: verify conversation + fetch history
        conv_task = asyncio.create_task(
            self._conv_repo.get_by_id(conversation_id, tenant_id, user_id)
        )
        history_task = asyncio.create_task(
            self._msg_repo.get_history(conversation_id, tenant_id, limit=20)
        )
        conv, history = await asyncio.gather(conv_task, history_task)

        if not conv:
            yield json.dumps({"error": "Conversation not found"})
            return

        # Save user message (parallel with intent detection)
        save_task = asyncio.create_task(
            self._msg_repo.create(
                conversation_id=conversation_id,
                tenant_id=tenant_id,
                role="user",
                content=content,
            )
        )

        # Fetch attachment context if document service is available
        attachments: list[dict] = []
        if self._doc_service:
            try:
                attachments = await self._doc_service.get_attachment_context(
                    conversation_id, tenant_id
                )
            except Exception:
                pass

        # Detect intent
        has_attachments = len(attachments) > 0
        has_kb = conv.get("mode") in ("knowledge_qa", "combined")
        intent = await self._intent_detector.detect(
            message=content,
            has_attachments=has_attachments,
            has_knowledge_base=has_kb,
            has_history=len(history) > 0,
        )

        # Resolve agent
        resolved = self._agent_resolver.resolve(
            intent=intent,
            product_id=product_id,
            tenant_id=tenant_id,
        )

        await save_task  # ensure user message saved before streaming

        # Send intent/agent metadata as first SSE event
        yield json.dumps({
            "type": "meta",
            "intent": intent.intent.value,
            "intent_confidence": round(intent.confidence, 2),
            "agent_id": resolved.agent_id,
            "agent_type": resolved.agent_type,
            "has_attachments": has_attachments,
        })

        # Get agent and stream response
        full_content: list[str] = []
        prompt_tokens = 0
        completion_tokens = 0

        if self._agent_registry:
            agent = await self._agent_registry.get_agent(resolved.agent_id)
            agent_ctx = AgentContext(
                conversation_id=conversation_id,
                user_id=user_id,
                tenant_id=tenant_id,
                product_id=product_id,
                message=content,
                history=history,
                attachments=attachments,
            )

            try:
                async for chunk in agent.stream(agent_ctx):
                    if chunk.content:
                        full_content.append(chunk.content)
                        yield json.dumps({"content": chunk.content, "done": False})
                    if chunk.prompt_tokens:
                        prompt_tokens = chunk.prompt_tokens
                    if chunk.completion_tokens:
                        completion_tokens = chunk.completion_tokens
            except Exception as exc:
                await logger.aerror("agent_stream_error", error=str(exc), agent=resolved.agent_id)
                error_msg = "\n\n*Agent error. Falling back.*"
                full_content.append(error_msg)
                yield json.dumps({"content": error_msg, "done": False})
        else:
            # Fallback: direct LLM call (no agent registry)
            config = self._llm.get_default_config(stream=True)
            messages = self._build_messages(history, content)
            try:
                async for chunk in self._llm.stream(messages, config):
                    if chunk.content:
                        full_content.append(chunk.content)
                        yield json.dumps({"content": chunk.content, "done": False})
                    if chunk.prompt_tokens:
                        prompt_tokens = chunk.prompt_tokens
                    if chunk.completion_tokens:
                        completion_tokens = chunk.completion_tokens
            except Exception as exc:
                await logger.aerror("llm_stream_error", error=str(exc))
                error_msg = "\n\n*LLM error. Please check that Ollama is running.*"
                full_content.append(error_msg)
                yield json.dumps({"content": error_msg, "done": False})

        assistant_content = "".join(full_content)
        used_model = self._llm.get_default_config().model

        # Save assistant message
        msg_id = None
        try:
            msg = await self._msg_repo.create(
                conversation_id=conversation_id,
                tenant_id=tenant_id,
                role="assistant",
                content=assistant_content,
                model=used_model,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                metadata={
                    "intent": intent.intent.value,
                    "agent_id": resolved.agent_id,
                    "agent_type": resolved.agent_type,
                },
            )
            msg_id = msg.get("id")
        except Exception as exc:
            await logger.aerror("message_save_error", error=str(exc))

        # Update conversation stats
        try:
            await self._conv_repo.update_message_stats(
                conversation_id, prompt_tokens, completion_tokens
            )
        except Exception as exc:
            await logger.aerror("stats_update_error", error=str(exc))

        await logger.ainfo(
            "chat_stream_completed",
            conversation_id=conversation_id,
            intent=intent.intent.value,
            agent=resolved.agent_id,
            model=used_model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )

        # Final done event
        yield json.dumps({
            "content": "",
            "done": True,
            "message_id": msg_id,
            "model": used_model,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
            "intent": intent.intent.value,
            "agent_type": resolved.agent_type,
        })

    async def generate_response(
        self,
        conversation_id: str,
        tenant_id: str,
        product_id: str,
        user_id: str,
        content: str,
    ) -> dict[str, Any]:
        """Non-streaming response generation."""
        conv = await self._conv_repo.get_by_id(conversation_id, tenant_id, user_id)
        if not conv:
            raise ValueError("Conversation not found or access denied")

        await self._msg_repo.create(
            conversation_id=conversation_id,
            tenant_id=tenant_id,
            role="user",
            content=content,
        )

        history = await self._msg_repo.get_history(conversation_id, tenant_id, limit=20)
        messages = self._build_messages(history, content)

        config = self._llm.get_default_config()
        response = await self._llm.generate(messages, config)

        msg = await self._msg_repo.create(
            conversation_id=conversation_id,
            tenant_id=tenant_id,
            role="assistant",
            content=response.content,
            model=response.model,
            prompt_tokens=response.prompt_tokens,
            completion_tokens=response.completion_tokens,
        )

        await self._conv_repo.update_message_stats(
            conversation_id, response.prompt_tokens, response.completion_tokens
        )

        return msg

    def _build_messages(
        self, history: list[dict[str, Any]], current_message: str
    ) -> list[LLMMessage]:
        messages = [
            LLMMessage(
                role=LLMRole.SYSTEM,
                content=(
                    "You are a helpful AI assistant on the Conversational AI Platform. "
                    "Be concise, accurate, and helpful. If you are unsure, say so."
                ),
            )
        ]
        for msg in history:
            role = LLMRole(msg["role"]) if msg["role"] in ("user", "assistant") else LLMRole.USER
            messages.append(LLMMessage(role=role, content=msg["content"]))
        return messages
