"""Echo/mock LLM provider — returns a helpful response without an external LLM.

Used as a fallback when no real LLM provider (Ollama, etc.) is reachable, so
the full platform flow can be tested end-to-end.
"""
import asyncio
from typing import AsyncIterator

from ai_platform_core.interfaces.llm_provider import (
    LLMProvider, LLMMessage, LLMConfig, LLMResponse, LLMStreamChunk,
)


_MOCK_RESPONSE = (
    "Hello! I'm the **AI Platform Echo Provider** — a built-in fallback that "
    "responds when no external LLM (like Ollama) is available.\n\n"
    "To get real AI responses, start Ollama on your host machine:\n\n"
    "```bash\n"
    "ollama serve\n"
    "ollama pull llama3.2\n"
    "```\n\n"
    "Once Ollama is running, restart the API container and your messages "
    "will be routed to the real model.\n\n"
    "For now, here's what I received from you:\n\n"
)


class EchoProvider(LLMProvider):
    """Mock provider that echoes the user's message with a helpful note."""

    async def generate(self, messages: list[LLMMessage], config: LLMConfig) -> LLMResponse:
        user_msg = self._last_user_message(messages)
        content = _MOCK_RESPONSE + f"> {user_msg}"
        return LLMResponse(
            content=content,
            model="echo-fallback",
            prompt_tokens=len(user_msg.split()),
            completion_tokens=len(content.split()),
            total_tokens=len(user_msg.split()) + len(content.split()),
            finish_reason="stop",
        )

    async def stream(
        self, messages: list[LLMMessage], config: LLMConfig
    ) -> AsyncIterator[LLMStreamChunk]:
        user_msg = self._last_user_message(messages)
        full = _MOCK_RESPONSE + f"> {user_msg}"

        # Simulate streaming word-by-word
        words = full.split(" ")
        for i, word in enumerate(words):
            token = word if i == 0 else " " + word
            yield LLMStreamChunk(
                content=token,
                finish_reason="stop" if i == len(words) - 1 else None,
            )
            await asyncio.sleep(0.02)  # 20ms per token — feels natural

    async def health_check(self) -> bool:
        return True

    def provider_name(self) -> str:
        return "echo"

    @staticmethod
    def _last_user_message(messages: list[LLMMessage]) -> str:
        for msg in reversed(messages):
            if msg.role.value == "user":
                return msg.content
        return "(no message)"
