"""Unit tests for intent detection."""
import pytest
from ai_platform_core.intelligence.intent.detector import IntentDetector, IntentType


@pytest.fixture
def detector():
    return IntentDetector()


@pytest.mark.asyncio
async def test_general_chat(detector):
    result = await detector.detect("Hello, how are you?")
    assert result.intent == IntentType.GENERAL_CHAT


@pytest.mark.asyncio
async def test_keyword_summary(detector):
    result = await detector.detect("Please summarize this document")
    assert result.intent == IntentType.DOCUMENT_SUMMARY
    assert result.confidence >= 0.85


@pytest.mark.asyncio
async def test_keyword_knowledge_search(detector):
    result = await detector.detect("Search knowledge base for revenue data")
    assert result.intent == IntentType.KNOWLEDGE_SEARCH


@pytest.mark.asyncio
async def test_attachment_qa_with_context(detector):
    result = await detector.detect(
        "What does this file say about pricing?",
        has_attachments=True,
    )
    assert result.intent == IntentType.ATTACHMENT_QA


@pytest.mark.asyncio
async def test_combined_qa(detector):
    result = await detector.detect(
        "Compare this file with what we have in our docs",
        has_attachments=True,
        has_knowledge_base=True,
    )
    assert result.intent == IntentType.COMBINED_QA


@pytest.mark.asyncio
async def test_follow_up(detector):
    result = await detector.detect("Tell me more", has_history=True)
    assert result.intent == IntentType.FOLLOW_UP


@pytest.mark.asyncio
async def test_workflow_keyword(detector):
    result = await detector.detect("Run workflow for onboarding")
    assert result.intent == IntentType.WORKFLOW_EXECUTION


@pytest.mark.asyncio
async def test_no_attachment_context_stays_general(detector):
    result = await detector.detect("What does the report contain?", has_attachments=False)
    assert result.intent == IntentType.GENERAL_CHAT
