"""Qdrant vector store implementation."""
import uuid
import structlog
from typing import Any
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import (
    Distance, VectorParams, PointStruct, Filter, FieldCondition,
    MatchValue, PayloadSchemaType, CreateAliasOperation,
)

from ai_platform_core.interfaces.vector_store import (
    VectorStore, VectorPoint, VectorSearchRequest, VectorSearchResult, CollectionConfig,
)

logger = structlog.get_logger()

_DISTANCE_MAP = {
    "Cosine": Distance.COSINE,
    "Euclid": Distance.EUCLID,
    "Dot": Distance.DOT,
}


class QdrantVectorStore(VectorStore):
    """VectorStore implementation backed by Qdrant."""

    def __init__(self, host: str = "localhost", port: int = 6333,
                 api_key: str | None = None, prefer_grpc: bool = True):
        self._client = AsyncQdrantClient(
            host=host, port=port, api_key=api_key, prefer_grpc=prefer_grpc,
        )

    async def create_collection(self, config: CollectionConfig) -> None:
        distance = _DISTANCE_MAP.get(config.distance, Distance.COSINE)
        await self._client.create_collection(
            collection_name=config.name,
            vectors_config=VectorParams(
                size=config.vector_size,
                distance=distance,
                on_disk=config.on_disk,
            ),
        )

        # Create payload indexes for filtering
        if config.payload_indexes:
            for field in config.payload_indexes:
                await self._client.create_payload_index(
                    collection_name=config.name,
                    field_name=field,
                    field_schema=PayloadSchemaType.KEYWORD,
                )

        await logger.ainfo("qdrant_collection_created", name=config.name, size=config.vector_size)

    async def delete_collection(self, name: str) -> None:
        await self._client.delete_collection(collection_name=name)

    async def collection_exists(self, name: str) -> bool:
        try:
            collections = await self._client.get_collections()
            return any(c.name == name for c in collections.collections)
        except Exception:
            return False

    async def upsert(self, collection: str, points: list[VectorPoint]) -> None:
        qdrant_points = [
            PointStruct(
                id=p.id,
                vector=p.vector,
                payload=p.payload,
            )
            for p in points
        ]

        # Batch upsert in chunks of 100
        batch_size = 100
        for i in range(0, len(qdrant_points), batch_size):
            batch = qdrant_points[i:i + batch_size]
            await self._client.upsert(collection_name=collection, points=batch)

    async def search(
        self, collection: str, request: VectorSearchRequest
    ) -> list[VectorSearchResult]:
        from qdrant_client.models import QueryRequest

        query_filter = self._build_filter(request.filters) if request.filters else None

        response = await self._client.query_points(
            collection_name=collection,
            query=request.query_vector,
            limit=request.limit,
            score_threshold=request.score_threshold,
            query_filter=query_filter,
            with_payload=request.with_payload,
            with_vectors=request.with_vectors,
        )

        return [
            VectorSearchResult(
                id=str(r.id),
                score=r.score,
                payload=r.payload or {},
                vector=r.vector if request.with_vectors else None,
            )
            for r in response.points
        ]

    async def delete_points(self, collection: str, point_ids: list[str]) -> None:
        await self._client.delete(
            collection_name=collection,
            points_selector=point_ids,
        )

    async def delete_by_filter(self, collection: str, filters: dict[str, Any]) -> None:
        query_filter = self._build_filter(filters)
        await self._client.delete(
            collection_name=collection,
            points_selector=query_filter,
        )

    async def get_collection_info(self, collection: str) -> dict[str, Any]:
        info = await self._client.get_collection(collection_name=collection)
        return {
            "name": collection,
            "points_count": info.points_count,
            "vectors_count": info.vectors_count,
            "status": info.status.value if info.status else "unknown",
            "config": {
                "vector_size": info.config.params.vectors.size if info.config else None,
                "distance": info.config.params.vectors.distance.value if info.config else None,
            },
        }

    @staticmethod
    def _build_filter(filters: dict[str, Any]) -> Filter:
        conditions = []
        for key, value in filters.items():
            if isinstance(value, list):
                for v in value:
                    conditions.append(FieldCondition(key=key, match=MatchValue(value=v)))
            else:
                conditions.append(FieldCondition(key=key, match=MatchValue(value=value)))
        return Filter(must=conditions)
