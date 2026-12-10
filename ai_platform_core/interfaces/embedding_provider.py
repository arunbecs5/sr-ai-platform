"""Embedding provider abstraction."""
from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class EmbeddingResult:
    embeddings: list[list[float]]
    model: str
    dimensions: int
    total_tokens: int = 0


@dataclass
class EmbeddingConfig:
    model: str
    dimensions: int | None = None
    batch_size: int = 32
    timeout: int = 60


class EmbeddingProvider(ABC):
    """Abstract embedding provider."""

    @abstractmethod
    async def embed(self, texts: list[str], config: EmbeddingConfig) -> EmbeddingResult: ...

    @abstractmethod
    async def embed_single(self, text: str, config: EmbeddingConfig) -> list[float]: ...

    @abstractmethod
    async def health_check(self) -> bool: ...

    @abstractmethod
    def provider_name(self) -> str: ...
