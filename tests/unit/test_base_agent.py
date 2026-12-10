"""Unit tests for base agent interface."""
import pytest
from ai_platform_core.agents.base_agent import (
    BaseAgent, AgentConfig, AgentContext, AgentResponse, AgentCapability,
)
from ai_platform_core.interfaces.llm_provider import LLMStreamChunk
from typing import AsyncIterator


class _SampleAgent(BaseAgent):
    """Concrete test implementation of BaseAgent."""

    async def execute(self, context: AgentContext) -> AgentResponse:
        return AgentResponse(content=f"Echo: {context.message}")

    async def stream(self, context: AgentContext) -> AsyncIterator[LLMStreamChunk]:
        for word in context.message.split():
            yield LLMStreamChunk(content=word + " ")


def test_agent_config():
    config = AgentConfig(
        agent_id="test-agent",
        name="Test Agent",
        capabilities=[AgentCapability.GENERAL_CHAT],
    )
    assert config.agent_id == "test-agent"
    assert config.temperature == 0.7
    assert AgentCapability.GENERAL_CHAT in config.capabilities


def test_agent_has_capability():
    config = AgentConfig(
        agent_id="test",
        name="Test",
        capabilities=[AgentCapability.GENERAL_CHAT, AgentCapability.KNOWLEDGE_RETRIEVAL],
    )
    agent = _SampleAgent(config)
    assert agent.has_capability(AgentCapability.GENERAL_CHAT)
    assert agent.has_capability(AgentCapability.KNOWLEDGE_RETRIEVAL)
    assert not agent.has_capability(AgentCapability.TOOL_EXECUTION)


@pytest.mark.asyncio
async def test_agent_execute():
    config = AgentConfig(agent_id="test", name="Test", capabilities=[AgentCapability.GENERAL_CHAT])
    agent = _SampleAgent(config)
    ctx = AgentContext(
        conversation_id="conv-1",
        user_id="user-1",
        tenant_id="tenant-1",
        product_id="product-1",
        message="hello world",
    )
    response = await agent.execute(ctx)
    assert response.content == "Echo: hello world"


@pytest.mark.asyncio
async def test_agent_stream():
    config = AgentConfig(agent_id="test", name="Test", capabilities=[AgentCapability.GENERAL_CHAT])
    agent = _SampleAgent(config)
    ctx = AgentContext(
        conversation_id="conv-1",
        user_id="user-1",
        tenant_id="tenant-1",
        product_id="product-1",
        message="hello world",
    )
    chunks = []
    async for chunk in agent.stream(ctx):
        chunks.append(chunk.content)
    assert "".join(chunks).strip() == "hello world"
