"""Attachment agent — answers questions about uploaded file attachments."""
from typing import Any, AsyncIterator

from ai_platform_core.agents.base_agent import (
    BaseAgent, AgentConfig, AgentContext, AgentResponse, AgentCapability,
)
from ai_platform_core.intelligence.context.builder import ContextBuilder, ContextSource
from ai_platform_core.interfaces.llm_provider import LLMProvider, LLMConfig, LLMStreamChunk

DEFAULT_SYSTEM_PROMPT = (
    "You are a document analysis assistant. Answer questions about the attached documents. "
    "Reference specific sections, pages, or content from the attachments in your answers. "
    "If the attachments don't contain relevant information, say so. "
    "Use markdown formatting."
)


class AttachmentAgent(BaseAgent):
    """Agent that answers questions about temporary file attachments."""

    def __init__(
        self,
        config: AgentConfig,
        llm_provider: LLMProvider,
        context_builder: ContextBuilder | None = None,
    ):
        super().__init__(config)
        self._llm = llm_provider
        self._ctx_builder = context_builder or ContextBuilder()

    @staticmethod
    def default_config() -> AgentConfig:
        return AgentConfig(
            agent_id="system:attachment",
            name="Document Q&A Assistant",
            version="1.0.0",
            description="Answers questions about uploaded file attachments",
            system_prompt=DEFAULT_SYSTEM_PROMPT,
            capabilities=[AgentCapability.ATTACHMENT_QA],
        )

    async def execute(self, context: AgentContext) -> AgentResponse:
        attachment_sources = self._build_attachment_sources(context.attachments)

        assembled = self._ctx_builder.build(
            system_prompt=self._config.system_prompt or DEFAULT_SYSTEM_PROMPT,
            user_message=context.message,
            history=context.history,
            attachment_context=attachment_sources,
        )

        llm_config = LLMConfig(
            model=self._config.model or "",
            temperature=self._config.temperature,
            max_tokens=self._config.max_tokens,
        )

        response = await self._llm.generate(assembled.messages, llm_config)

        return AgentResponse(
            content=response.content,
            prompt_tokens=response.prompt_tokens,
            completion_tokens=response.completion_tokens,
            metadata={
                "agent_id": self._config.agent_id,
                "model": response.model,
                "context_sources": assembled.sources_used,
                "attachments_used": len(attachment_sources),
            },
        )

    async def stream(self, context: AgentContext) -> AsyncIterator[LLMStreamChunk]:
        attachment_sources = self._build_attachment_sources(context.attachments)

        assembled = self._ctx_builder.build(
            system_prompt=self._config.system_prompt or DEFAULT_SYSTEM_PROMPT,
            user_message=context.message,
            history=context.history,
            attachment_context=attachment_sources,
        )

        llm_config = LLMConfig(
            model=self._config.model or "",
            temperature=self._config.temperature,
            max_tokens=self._config.max_tokens,
            stream=True,
        )

        async for chunk in self._llm.stream(assembled.messages, llm_config):
            yield chunk

    @staticmethod
    def _build_attachment_sources(
        attachments: list[dict[str, Any]],
    ) -> list[ContextSource]:
        sources = []
        for i, att in enumerate(attachments):
            filename = att.get("filename", f"Attachment {i + 1}")
            content = att.get("content", "")
            page = att.get("page_number")

            header = f"[Attachment: {filename}"
            if page:
                header += f", Page {page}"
            header += "]"

            sources.append(ContextSource(
                source_type="attachment",
                content=f"{header}\n{content}",
                metadata=att,
                priority=100 - i,  # first attachments = highest priority
            ))
        return sources
