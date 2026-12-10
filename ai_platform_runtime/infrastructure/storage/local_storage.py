"""Local filesystem storage implementation."""
import hashlib
import os
from pathlib import Path
from typing import AsyncIterator

from ai_platform_core.interfaces.storage import StorageClient, StorageObject


class LocalStorageClient(StorageClient):
    """StorageClient implementation using local filesystem."""

    def __init__(self, base_path: str):
        self._base_path = Path(base_path)
        self._base_path.mkdir(parents=True, exist_ok=True)

    def _resolve(self, key: str) -> Path:
        resolved = (self._base_path / key).resolve()
        if not str(resolved).startswith(str(self._base_path.resolve())):
            raise ValueError(f"Path traversal detected: {key}")
        return resolved

    async def put(
        self,
        key: str,
        data: bytes | AsyncIterator[bytes],
        content_type: str = "application/octet-stream",
        metadata: dict[str, str] | None = None,
    ) -> StorageObject:
        path = self._resolve(key)
        path.parent.mkdir(parents=True, exist_ok=True)

        if isinstance(data, bytes):
            file_data = data
        else:
            chunks = []
            async for chunk in data:
                chunks.append(chunk)
            file_data = b"".join(chunks)

        path.write_bytes(file_data)
        etag = hashlib.md5(file_data).hexdigest()

        return StorageObject(
            key=key,
            size=len(file_data),
            content_type=content_type,
            etag=etag,
            metadata=metadata,
        )

    async def get(self, key: str) -> bytes:
        path = self._resolve(key)
        if not path.exists():
            raise FileNotFoundError(f"Object not found: {key}")
        return path.read_bytes()

    async def get_stream(self, key: str) -> AsyncIterator[bytes]:
        path = self._resolve(key)
        if not path.exists():
            raise FileNotFoundError(f"Object not found: {key}")
        chunk_size = 64 * 1024
        with open(path, "rb") as f:
            while True:
                chunk = f.read(chunk_size)
                if not chunk:
                    break
                yield chunk

    async def delete(self, key: str) -> None:
        path = self._resolve(key)
        if path.exists():
            path.unlink()

    async def exists(self, key: str) -> bool:
        return self._resolve(key).exists()

    async def get_metadata(self, key: str) -> StorageObject:
        path = self._resolve(key)
        if not path.exists():
            raise FileNotFoundError(f"Object not found: {key}")
        stat = path.stat()
        return StorageObject(
            key=key,
            size=stat.st_size,
            content_type="application/octet-stream",
        )

    async def list_objects(self, prefix: str) -> list[StorageObject]:
        base = self._resolve(prefix) if prefix else self._base_path
        results = []
        if base.is_dir():
            for path in base.rglob("*"):
                if path.is_file():
                    rel = str(path.relative_to(self._base_path)).replace(os.sep, "/")
                    stat = path.stat()
                    results.append(StorageObject(
                        key=rel,
                        size=stat.st_size,
                        content_type="application/octet-stream",
                    ))
        return results
