"""Unit tests for core interfaces — verify contracts are well-formed."""
import pytest
from ai_platform_core.interfaces.storage import StorageClient, StorageObject, StorageType
from ai_platform_core.interfaces.vector_store import (
    VectorStore, VectorPoint, VectorSearchRequest, VectorSearchResult, CollectionConfig,
)
from ai_platform_core.interfaces.message_bus import MessageBus, Event
from ai_platform_core.interfaces.llm_provider import (
    LLMProvider, LLMMessage, LLMConfig, LLMResponse, LLMStreamChunk, LLMRole,
)
from ai_platform_core.interfaces.embedding_provider import (
    EmbeddingProvider, EmbeddingResult, EmbeddingConfig,
)


def test_storage_object_creation():
    obj = StorageObject(key="test/file.pdf", size=1024, content_type="application/pdf")
    assert obj.key == "test/file.pdf"
    assert obj.size == 1024
    assert obj.content_type == "application/pdf"
    assert obj.etag is None


def test_storage_type_enum():
    assert StorageType.LOCAL == "local"
    assert StorageType.S3 == "s3"
    assert StorageType.GCS == "gcs"
    assert StorageType.AZURE == "azure"


def test_vector_point_creation():
    point = VectorPoint(id="p1", vector=[0.1, 0.2, 0.3], payload={"doc_id": "d1"})
    assert point.id == "p1"
    assert len(point.vector) == 3
    assert point.payload["doc_id"] == "d1"


def test_vector_search_request_defaults():
    req = VectorSearchRequest(query_vector=[0.1, 0.2])
    assert req.limit == 10
    assert req.score_threshold is None
    assert req.with_payload is True
    assert req.with_vectors is False


def test_collection_config():
    cfg = CollectionConfig(name="test_coll", vector_size=768)
    assert cfg.distance == "Cosine"
    assert cfg.on_disk is False


def test_event_creation():
    event = Event(event_type="document.uploaded", payload={"doc_id": "123"})
    assert event.event_type == "document.uploaded"
    assert event.event_id  # auto-generated
    assert event.correlation_id is None


def test_llm_message():
    msg = LLMMessage(role=LLMRole.USER, content="Hello")
    assert msg.role == LLMRole.USER
    assert msg.content == "Hello"
    assert msg.tool_calls is None


def test_llm_config_defaults():
    cfg = LLMConfig(model="llama3.2")
    assert cfg.temperature == 0.7
    assert cfg.max_tokens == 4096
    assert cfg.stream is False
    assert cfg.timeout == 120


def test_llm_response():
    resp = LLMResponse(
        content="Hello!", model="llama3.2",
        prompt_tokens=10, completion_tokens=5, total_tokens=15
    )
    assert resp.total_tokens == 15
    assert resp.finish_reason is None


def test_embedding_config():
    cfg = EmbeddingConfig(model="nomic-embed-text", dimensions=768)
    assert cfg.batch_size == 32


def test_embedding_result():
    result = EmbeddingResult(
        embeddings=[[0.1, 0.2, 0.3]], model="nomic-embed-text", dimensions=3
    )
    assert len(result.embeddings) == 1
    assert result.total_tokens == 0
