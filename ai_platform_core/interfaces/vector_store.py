"""Vector store abstraction for embedding search."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class VectorSearchResult:
    id: str
    score: float
    payload: dict[str, Any]
    vector: list[float] | None = None


@dataclass
class VectorSearchRequest:
    query_vector: list[float]
    limit: int = 10
    score_threshold: float | None = None
    filters: dict[str, Any] | None = None
    with_payload: bool = True
    with_vectors: bool = False


@dataclass
class VectorPoint:
    id: str
    vector: list[float]
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass
class CollectionConfig:
    name: str
    vector_size: int
    distance: str = "Cosine"
    on_disk: bool = False
    payload_indexes: list[str] | None = None


class VectorStore(ABC):
    """Abstract vector store for embedding operations."""

    @abstractmethod
    async def create_collection(self, config: CollectionConfig) -> None: ...

    @abstractmethod
    async def delete_collection(self, name: str) -> None: ...

    @abstractmethod
    async def collection_exists(self, name: str) -> bool: ...

    @abstractmethod
    async def upsert(self, collection: str, points: list[VectorPoint]) -> None: ...

    @abstractmethod
    async def search(
        self, collection: str, request: VectorSearchRequest
    ) -> list[VectorSearchResult]: ...

    @abstractmethod
    async def delete_points(self, collection: str, point_ids: list[str]) -> None: ...

    @abstractmethod
    async def delete_by_filter(self, collection: str, filters: dict[str, Any]) -> None: ...

    @abstractmethod
    async def get_collection_info(self, collection: str) -> dict[str, Any]: ...
