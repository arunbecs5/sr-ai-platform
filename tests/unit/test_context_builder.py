"""Unit tests for context builder."""
import pytest
from ai_platform_core.intelligence.context.builder import ContextBuilder, ContextSource
from ai_platform_core.interfaces.llm_provider import LLMRole


def test_basic_build():
    builder = ContextBuilder(max_context_tokens=4096)
    result = builder.build(
        system_prompt="You are helpful.",
        user_message="Hello",
    )
    assert len(result.messages) == 2
    assert result.messages[0].role == LLMRole.SYSTEM
    assert result.messages[1].role == LLMRole.USER
    assert result.messages[1].content == "Hello"
    assert not result.truncated


def test_build_with_history():
    builder = ContextBuilder()
    history = [
        {"role": "user", "content": "Hi"},
        {"role": "assistant", "content": "Hello!"},
    ]
    result = builder.build(
        system_prompt="System.",
        user_message="How are you?",
        history=history,
    )
    # system + 2 history + user = 4
    assert len(result.messages) == 4
    assert result.messages[1].content == "Hi"
    assert result.messages[2].content == "Hello!"
    assert result.messages[3].content == "How are you?"


def test_build_with_knowledge():
    builder = ContextBuilder()
    kb = [
        ContextSource(
            source_type="knowledge",
            content="Revenue was $10M in Q3.",
            priority=90,
            metadata={"document_id": "doc1"},
        ),
    ]
    result = builder.build(
        system_prompt="System.",
        user_message="What was revenue?",
        knowledge_context=kb,
    )
    assert "knowledge" in result.sources_used[1] or any("knowledge" in s for s in result.sources_used)
    # Find the knowledge message
    kb_msg = [m for m in result.messages if "Revenue" in m.content]
    assert len(kb_msg) == 1


def test_build_with_attachments():
    builder = ContextBuilder()
    att = [
        ContextSource(
            source_type="attachment",
            content="Contract terms: 12 months.",
            priority=100,
            metadata={"document_id": "att1"},
        ),
    ]
    result = builder.build(
        system_prompt="System.",
        user_message="What are the terms?",
        attachment_context=att,
    )
    att_msg = [m for m in result.messages if "Contract" in m.content]
    assert len(att_msg) == 1


def test_token_budget_truncation():
    builder = ContextBuilder(max_context_tokens=50)
    long_history = [
        {"role": "user", "content": "x " * 500},
        {"role": "assistant", "content": "y " * 500},
    ]
    result = builder.build(
        system_prompt="Short.",
        user_message="Hi",
        history=long_history,
    )
    assert result.truncated
    # Should still have system + user at minimum
    assert len(result.messages) >= 2


def test_sources_used_deduplication():
    builder = ContextBuilder()
    history = [
        {"role": "user", "content": "One"},
        {"role": "assistant", "content": "Two"},
        {"role": "user", "content": "Three"},
    ]
    result = builder.build(
        system_prompt="System.",
        user_message="Four",
        history=history,
    )
    # "history" should appear once, not 3 times
    assert result.sources_used.count("history") == 1
