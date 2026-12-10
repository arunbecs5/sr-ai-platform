"""General chat agent — handles open-ended conversations."""
from typing import AsyncIterator

from ai_platform_core.agents.base_agent import (
    BaseAgent, AgentConfig, AgentContext, AgentResponse, AgentCapability,
)
from ai_platform_core.intelligence.context.builder import ContextBuilder
from ai_platform_core.interfaces.llm_provider import LLMProvider, LLMConfig, LLMStreamChunk

DEFAULT_SYSTEM_PROMPT = (
    "You are a helpful, accurate, and concise AI assistant. "
    "Answer the user's question directly. If you are unsure, say so. "
    "Use markdown formatting where appropriate."
)


class GeneralAgent(BaseAgent):
    """Agent for general-purpose chat with no specialized retrieval."""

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
            agent_id="system:general",
            name="General Assistant",
            version="1.0.0",
            description="General-purpose conversational AI agent",
            system_prompt=DEFAULT_SYSTEM_PROMPT,
            capabilities=[AgentCapability.GENERAL_CHAT],
        )

    async def execute(self, context: AgentContext) -> AgentResponse:
        assembled = self._ctx_builder.build(
            system_prompt=self._config.system_prompt or DEFAULT_SYSTEM_PROMPT,
            user_message=context.message,
            history=context.history,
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
                "context_truncated": assembled.truncated,
            },
        )

    async def stream(self, context: AgentContext) -> AsyncIterator[LLMStreamChunk]:
        assembled = self._ctx_builder.build(
            system_prompt=self._config.system_prompt or DEFAULT_SYSTEM_PROMPT,
            user_message=context.message,
            history=context.history,
        )

        llm_config = LLMConfig(
            model=self._config.model or "",
            temperature=self._config.temperature,
            max_tokens=self._config.max_tokens,
            stream=True,
        )

        async for chunk in self._llm.stream(assembled.messages, llm_config):
            yield chunk
