"""LLM Gateway — unified interface to LLM providers."""
import time
import structlog
from typing import AsyncIterator

from ai_platform_core.interfaces.llm_provider import (
    LLMProvider, LLMMessage, LLMConfig, LLMResponse, LLMStreamChunk,
)
from ai_platform_runtime.config.settings import get_settings

logger = structlog.get_logger()

# Cache health status for 30 seconds to avoid per-request overhead
_HEALTH_CACHE_TTL = 30.0


class LLMGateway:
    """Unified LLM access layer supporting multiple providers.

    Automatically falls back to the built-in echo provider when the
    configured provider (e.g. Ollama) is unreachable.
    """

    def __init__(self):
        self._providers: dict[str, LLMProvider] = {}
        self._health_cache: dict[str, tuple[bool, float]] = {}
        self._initialize_providers()

    def _initialize_providers(self) -> None:
        settings = get_settings()

        from ai_platform_core.llm.providers.echo_provider import EchoProvider
        self._providers["echo"] = EchoProvider()

        if settings.llm.default_provider == "ollama":
            from ai_platform_core.llm.providers.ollama_provider import OllamaProvider
            self._providers["ollama"] = OllamaProvider(
                base_url=settings.llm.ollama_base_url,
            )

    def get_provider(self, name: str | None = None) -> LLMProvider:
        settings = get_settings()
        provider_name = name or settings.llm.default_provider
        provider = self._providers.get(provider_name)
        if not provider:
            raise ValueError(f"LLM provider '{provider_name}' not configured")
        return provider

    async def _is_healthy(self, provider: LLMProvider) -> bool:
        """Check health with TTL cache to avoid per-request latency."""
        name = provider.provider_name()
        now = time.monotonic()
        cached = self._health_cache.get(name)
        if cached and (now - cached[1]) < _HEALTH_CACHE_TTL:
            return cached[0]

        healthy = await provider.health_check()
        self._health_cache[name] = (healthy, now)
        return healthy

    async def _get_healthy_provider(self, name: str | None = None) -> LLMProvider:
        """Return the requested provider if healthy, otherwise fall back to echo."""
        provider = self.get_provider(name)
        if await self._is_healthy(provider):
            return provider

        await logger.awarn(
            "llm_provider_unhealthy_falling_back",
            provider=provider.provider_name(),
            fallback="echo",
        )
        return self._providers["echo"]

    def get_default_config(self, stream: bool = False) -> LLMConfig:
        settings = get_settings()
        return LLMConfig(
            model=settings.llm.default_model,
            temperature=settings.llm.default_temperature,
            max_tokens=settings.llm.default_max_tokens,
            timeout=settings.llm.request_timeout,
            stream=stream,
        )

    async def generate(
        self,
        messages: list[LLMMessage],
        config: LLMConfig,
        provider_name: str | None = None,
    ) -> LLMResponse:
        provider = await self._get_healthy_provider(provider_name)
        return await provider.generate(messages, config)

    async def stream(
        self,
        messages: list[LLMMessage],
        config: LLMConfig,
        provider_name: str | None = None,
    ) -> AsyncIterator[LLMStreamChunk]:
        provider = await self._get_healthy_provider(provider_name)
        async for chunk in provider.stream(messages, config):
            yield chunk

    async def health_check(self, provider_name: str | None = None) -> bool:
        try:
            provider = self.get_provider(provider_name)
            return await provider.health_check()
        except Exception:
            return False
