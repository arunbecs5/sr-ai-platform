"""Ollama embedding provider using nomic-embed-text or other models."""
import httpx
import structlog
from ai_platform_core.interfaces.embedding_provider import (
    EmbeddingProvider, EmbeddingResult, EmbeddingConfig,
)

logger = structlog.get_logger()


class OllamaEmbeddingProvider(EmbeddingProvider):
    """Generate embeddings using Ollama's embedding API."""

    def __init__(self, base_url: str = "http://localhost:11434"):
        self._base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(
            base_url=self._base_url,
            timeout=httpx.Timeout(connect=5.0, read=120.0, write=10.0, pool=10.0),
            limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
        )

    async def embed(self, texts: list[str], config: EmbeddingConfig) -> EmbeddingResult:
        """Generate embeddings for a batch of texts."""
        all_embeddings: list[list[float]] = []
        batch_size = config.batch_size or 32

        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            for text in batch:
                resp = await self._client.post("/api/embed", json={
                    "model": config.model,
                    "input": text,
                })
                resp.raise_for_status()
                data = resp.json()
                embeddings = data.get("embeddings", [])
                if embeddings:
                    all_embeddings.append(embeddings[0])
                else:
                    all_embeddings.append([])

        dimensions = len(all_embeddings[0]) if all_embeddings and all_embeddings[0] else 0

        return EmbeddingResult(
            embeddings=all_embeddings,
            model=config.model,
            dimensions=dimensions,
        )

    async def embed_single(self, text: str, config: EmbeddingConfig) -> list[float]:
        resp = await self._client.post("/api/embed", json={
            "model": config.model,
            "input": text,
        })
        resp.raise_for_status()
        data = resp.json()
        embeddings = data.get("embeddings", [])
        return embeddings[0] if embeddings else []

    async def health_check(self) -> bool:
        try:
            resp = await self._client.get("/api/tags")
            return resp.status_code == 200
        except Exception:
            return False

    def provider_name(self) -> str:
        return "ollama"
