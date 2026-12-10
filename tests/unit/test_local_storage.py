"""Unit tests for local filesystem storage adapter."""
import pytest
import tempfile
import os
from ai_platform_runtime.infrastructure.storage.local_storage import LocalStorageClient


@pytest.fixture
def storage(tmp_path):
    return LocalStorageClient(str(tmp_path))


@pytest.mark.asyncio
async def test_put_and_get(storage):
    obj = await storage.put("test/file.txt", b"hello world", content_type="text/plain")
    assert obj.key == "test/file.txt"
    assert obj.size == 11
    assert obj.content_type == "text/plain"
    assert obj.etag is not None

    data = await storage.get("test/file.txt")
    assert data == b"hello world"


@pytest.mark.asyncio
async def test_exists(storage):
    assert not await storage.exists("missing.txt")
    await storage.put("present.txt", b"data")
    assert await storage.exists("present.txt")


@pytest.mark.asyncio
async def test_delete(storage):
    await storage.put("to_delete.txt", b"data")
    assert await storage.exists("to_delete.txt")
    await storage.delete("to_delete.txt")
    assert not await storage.exists("to_delete.txt")


@pytest.mark.asyncio
async def test_get_metadata(storage):
    await storage.put("meta.txt", b"content")
    meta = await storage.get_metadata("meta.txt")
    assert meta.size == 7
    assert meta.key == "meta.txt"


@pytest.mark.asyncio
async def test_get_nonexistent_raises(storage):
    with pytest.raises(FileNotFoundError):
        await storage.get("does_not_exist.txt")


@pytest.mark.asyncio
async def test_list_objects(storage):
    await storage.put("dir/a.txt", b"a")
    await storage.put("dir/b.txt", b"bb")
    await storage.put("other.txt", b"other")

    objects = await storage.list_objects("dir")
    assert len(objects) == 2
    keys = {o.key for o in objects}
    assert "dir/a.txt" in keys
    assert "dir/b.txt" in keys


@pytest.mark.asyncio
async def test_path_traversal_protection(storage):
    with pytest.raises(ValueError, match="Path traversal"):
        await storage.put("../../etc/passwd", b"exploit")


@pytest.mark.asyncio
async def test_get_stream(storage):
    content = b"streaming content " * 100
    await storage.put("stream.txt", content)
    chunks = []
    async for chunk in storage.get_stream("stream.txt"):
        chunks.append(chunk)
    assert b"".join(chunks) == content
