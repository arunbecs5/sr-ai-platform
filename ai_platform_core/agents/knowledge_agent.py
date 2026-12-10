"""Knowledge agent — answers questions using retrieved knowledge base content."""
from typing import Any, AsyncIterator

from ai_platform_core.agents.base_agent import (
    BaseAgent, AgentConfig, AgentContext, AgentResponse, AgentCapability,
)
from ai_platform_core.intelligence.context.builder import ContextBuilder, ContextSource
from ai_platform_core.interfaces.llm_provider import LLMProvider, LLMConfig, LLMStreamChunk

DEFAULT_SYSTEM_PROMPT = (
    "You are a knowledge assistant. Answer questions using ONLY the provided knowledge context. "
    "If the context does not contain enough information, say so clearly. "
    "Always cite your sources by referencing the document name and page number when available. "
    "Use markdown formatting."
)


class KnowledgeAgent(BaseAgent):
    """Agent that answers questions grounded in retrieved knowledge base content."""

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
            agent_id="system:knowledge",
            name="Knowledge Assistant",
            version="1.0.0",
            description="Answers questions from the knowledge base with citations",
            system_prompt=DEFAULT_SYSTEM_PROMPT,
            capabilities=[AgentCapability.KNOWLEDGE_RETRIEVAL],
        )

    async def execute(self, context: AgentContext) -> AgentResponse:
        knowledge_sources = self._build_knowledge_sources(context.knowledge_context)

        assembled = self._ctx_builder.build(
            system_prompt=self._config.system_prompt or DEFAULT_SYSTEM_PROMPT,
            user_message=context.message,
            history=context.history,
            knowledge_context=knowledge_sources,
        )

        llm_config = LLMConfig(
            model=self._config.model or "",
            temperature=self._config.temperature,
            max_tokens=self._config.max_tokens,
        )

        response = await self._llm.generate(assembled.messages, llm_config)

        citations = self._extract_citations(context.knowledge_context)

        return AgentResponse(
            content=response.content,
            citations=citations,
            prompt_tokens=response.prompt_tokens,
            completion_tokens=response.completion_tokens,
            metadata={
                "agent_id": self._config.agent_id,
                "model": response.model,
                "context_sources": assembled.sources_used,
                "knowledge_chunks_used": len(knowledge_sources),
            },
        )

    async def stream(self, context: AgentContext) -> AsyncIterator[LLMStreamChunk]:
        knowledge_sources = self._build_knowledge_sources(context.knowledge_context)

        assembled = self._ctx_builder.build(
            system_prompt=self._config.system_prompt or DEFAULT_SYSTEM_PROMPT,
            user_message=context.message,
            history=context.history,
            knowledge_context=knowledge_sources,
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
    def _build_knowledge_sources(
        knowledge_context: list[dict[str, Any]],
    ) -> list[ContextSource]:
        sources = []
        for i, item in enumerate(knowledge_context):
            content = item.get("content", "")
            doc_name = item.get("document_name", f"Document {i + 1}")
            page = item.get("page_number")
            score = item.get("score", 0)

            header = f"[Source: {doc_name}"
            if page:
                header += f", Page {page}"
            header += f", Relevance: {score:.2f}]"

            sources.append(ContextSource(
                source_type="knowledge",
                content=f"{header}\n{content}",
                metadata=item,
                priority=int(score * 100),
            ))
        return sources

    @staticmethod
    def _extract_citations(knowledge_context: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [
            {
                "document_id": item.get("document_id"),
                "document_name": item.get("document_name"),
                "page_number": item.get("page_number"),
                "chunk_id": item.get("chunk_id"),
                "score": item.get("score"),
                "excerpt": (item.get("content", "")[:200] + "...")
                           if len(item.get("content", "")) > 200
                           else item.get("content", ""),
            }
            for item in knowledge_context
        ]
