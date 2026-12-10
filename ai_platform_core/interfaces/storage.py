"""Storage abstraction for file persistence."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import AsyncIterator


class StorageType(str, Enum):
    LOCAL = "local"
    GCS = "gcs"
    S3 = "s3"
    AZURE = "azure"


@dataclass(frozen=True)
class StorageObject:
    key: str
    size: int
    content_type: str
    etag: str | None = None
    metadata: dict[str, str] | None = None


class StorageClient(ABC):
    """Abstract storage client for file operations."""

    @abstractmethod
    async def put(
        self,
        key: str,
        data: bytes | AsyncIterator[bytes],
        content_type: str = "application/octet-stream",
        metadata: dict[str, str] | None = None,
    ) -> StorageObject: ...

    @abstractmethod
    async def get(self, key: str) -> bytes: ...

    @abstractmethod
    async def get_stream(self, key: str) -> AsyncIterator[bytes]: ...

    @abstractmethod
    async def delete(self, key: str) -> None: ...

    @abstractmethod
    async def exists(self, key: str) -> bool: ...

    @abstractmethod
    async def get_metadata(self, key: str) -> StorageObject: ...

    @abstractmethod
    async def list_objects(self, prefix: str) -> list[StorageObject]: ...
