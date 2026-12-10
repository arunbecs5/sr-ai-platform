"""Ollama LLM provider implementation."""
import httpx
import json
import structlog
from typing import AsyncIterator

from ai_platform_core.interfaces.llm_provider import (
    LLMProvider, LLMMessage, LLMConfig, LLMResponse, LLMStreamChunk,
)

logger = structlog.get_logger()


class OllamaProvider(LLMProvider):
    """LLM provider for Ollama (local model execution)."""

    def __init__(self, base_url: str = "http://localhost:11434"):
        self._base_url = base_url.rstrip("/")
        # Persistent client — avoids connection setup overhead per request
        self._client = httpx.AsyncClient(
            base_url=self._base_url,
            timeout=httpx.Timeout(connect=5.0, read=120.0, write=10.0, pool=10.0),
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        )

    async def generate(self, messages: list[LLMMessage], config: LLMConfig) -> LLMResponse:
        payload = self._build_payload(messages, config, stream=False)
        resp = await self._client.post("/api/chat", json=payload)
        resp.raise_for_status()
        data = resp.json()

        message = data.get("message", {})
        return LLMResponse(
            content=message.get("content", ""),
            model=data.get("model", config.model),
            prompt_tokens=data.get("prompt_eval_count", 0),
            completion_tokens=data.get("eval_count", 0),
            total_tokens=data.get("prompt_eval_count", 0) + data.get("eval_count", 0),
            finish_reason="stop" if data.get("done") else None,
        )

    async def stream(
        self, messages: list[LLMMessage], config: LLMConfig
    ) -> AsyncIterator[LLMStreamChunk]:
        payload = self._build_payload(messages, config, stream=True)

        async with self._client.stream("POST", "/api/chat", json=payload) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line.strip():
                    continue
                try:
                    data = json.loads(line)
                except json.JSONDecodeError:
                    continue

                message = data.get("message", {})
                content = message.get("content", "")
                is_done = data.get("done", False)

                prompt_tokens = data.get("prompt_eval_count", 0) if is_done else 0
                completion_tokens = data.get("eval_count", 0) if is_done else 0

                if content or is_done:
                    yield LLMStreamChunk(
                        content=content,
                        finish_reason="stop" if is_done else None,
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                    )

    async def health_check(self) -> bool:
        try:
            resp = await self._client.get("/api/tags")
            return resp.status_code == 200
        except Exception:
            return False

    def provider_name(self) -> str:
        return "ollama"

    def _build_payload(
        self, messages: list[LLMMessage], config: LLMConfig, stream: bool
    ) -> dict:
        return {
            "model": config.model,
            "messages": [
                {"role": m.role.value, "content": m.content} for m in messages
            ],
            "stream": stream,
            "options": {
                "temperature": config.temperature,
                "num_predict": config.max_tokens,
                "top_p": config.top_p,
            },
        }
