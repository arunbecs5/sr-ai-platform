"""Unit tests for agent resolver."""
import pytest
from ai_platform_core.intelligence.resolver.agent_resolver import AgentResolver, ResolvedAgent
from ai_platform_core.intelligence.intent.detector import DetectedIntent, IntentType


def test_resolve_general_chat_default():
    resolver = AgentResolver()
    intent = DetectedIntent(intent=IntentType.GENERAL_CHAT, confidence=0.9)
    result = resolver.resolve(intent, product_id="p1", tenant_id="t1")
    assert result.agent_type == "general"
    assert result.agent_id == "system:general"


def test_resolve_knowledge_search_default():
    resolver = AgentResolver()
    intent = DetectedIntent(intent=IntentType.KNOWLEDGE_SEARCH, confidence=0.85)
    result = resolver.resolve(intent, product_id="p1", tenant_id="t1")
    assert result.agent_type == "knowledge"
    assert result.agent_id == "system:knowledge"


def test_resolve_attachment_qa_default():
    resolver = AgentResolver()
    intent = DetectedIntent(intent=IntentType.ATTACHMENT_QA, confidence=0.90)
    result = resolver.resolve(intent, product_id="p1", tenant_id="t1")
    assert result.agent_type == "attachment"


def test_resolve_with_registered_agent():
    agents = [
        {
            "id": "custom-agent-1",
            "name": "Custom KB Agent",
            "product_id": "p1",
            "tenant_id": "t1",
            "agent_type": "knowledge",
            "capabilities": ["knowledge_retrieval"],
            "is_active": True,
            "is_system": False,
        }
    ]
    resolver = AgentResolver(registered_agents=agents)
    intent = DetectedIntent(intent=IntentType.KNOWLEDGE_SEARCH, confidence=0.9)
    result = resolver.resolve(intent, product_id="p1", tenant_id="t1")
    assert result.agent_id == "custom-agent-1"
    assert result.agent_type == "knowledge"


def test_resolve_ignores_inactive_agents():
    agents = [
        {
            "id": "inactive-1",
            "name": "Inactive Agent",
            "product_id": "p1",
            "agent_type": "general",
            "capabilities": ["general_chat"],
            "is_active": False,
        }
    ]
    resolver = AgentResolver(registered_agents=agents)
    intent = DetectedIntent(intent=IntentType.GENERAL_CHAT, confidence=0.9)
    result = resolver.resolve(intent, product_id="p1", tenant_id="t1")
    assert result.agent_id == "system:general"


def test_resolve_respects_product_isolation():
    agents = [
        {
            "id": "wrong-product",
            "name": "Other Product Agent",
            "product_id": "p2",
            "agent_type": "general",
            "capabilities": ["general_chat"],
            "is_active": True,
            "is_system": False,
        }
    ]
    resolver = AgentResolver(registered_agents=agents)
    intent = DetectedIntent(intent=IntentType.GENERAL_CHAT, confidence=0.9)
    result = resolver.resolve(intent, product_id="p1", tenant_id="t1")
    assert result.agent_id == "system:general"
