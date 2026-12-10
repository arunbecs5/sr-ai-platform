"""Agent resolver — selects the best agent for a detected intent."""
from dataclasses import dataclass
from typing import Any

from ai_platform_core.intelligence.intent.detector import DetectedIntent, IntentType
from ai_platform_core.agents.base_agent import AgentCapability


@dataclass
class ResolvedAgent:
    agent_id: str
    agent_type: str
    confidence: float
    reasoning: str


# Maps intents to required agent capabilities
_INTENT_CAPABILITY_MAP: dict[IntentType, list[AgentCapability]] = {
    IntentType.GENERAL_CHAT: [AgentCapability.GENERAL_CHAT],
    IntentType.DOCUMENT_SUMMARY: [AgentCapability.ATTACHMENT_QA],
    IntentType.ATTACHMENT_QA: [AgentCapability.ATTACHMENT_QA],
    IntentType.KNOWLEDGE_SEARCH: [AgentCapability.KNOWLEDGE_RETRIEVAL],
    IntentType.COMBINED_QA: [AgentCapability.ATTACHMENT_QA, AgentCapability.KNOWLEDGE_RETRIEVAL],
    IntentType.TOOL_ACTION: [AgentCapability.TOOL_EXECUTION],
    IntentType.WORKFLOW_EXECUTION: [AgentCapability.WORKFLOW_EXECUTION],
    IntentType.FOLLOW_UP: [AgentCapability.GENERAL_CHAT],
    IntentType.CLARIFICATION_REQUIRED: [AgentCapability.GENERAL_CHAT],
}

# Default agent type for each intent when no registered agents match
_INTENT_DEFAULT_AGENT: dict[IntentType, str] = {
    IntentType.GENERAL_CHAT: "general",
    IntentType.DOCUMENT_SUMMARY: "attachment",
    IntentType.ATTACHMENT_QA: "attachment",
    IntentType.KNOWLEDGE_SEARCH: "knowledge",
    IntentType.COMBINED_QA: "knowledge",
    IntentType.TOOL_ACTION: "action",
    IntentType.WORKFLOW_EXECUTION: "workflow",
    IntentType.FOLLOW_UP: "general",
    IntentType.CLARIFICATION_REQUIRED: "general",
}


class AgentResolver:
    """Resolves which agent should handle a request based on intent and context."""

    def __init__(self, registered_agents: list[dict[str, Any]] | None = None):
        self._agents = registered_agents or []

    def resolve(
        self,
        intent: DetectedIntent,
        product_id: str,
        tenant_id: str,
        user_roles: list[str] | None = None,
    ) -> ResolvedAgent:
        """Select the best agent for the given intent and context.

        Resolution order:
        1. Find registered agents matching required capabilities + product/tenant
        2. Fall back to the default agent type for the intent
        """
        required_caps = _INTENT_CAPABILITY_MAP.get(
            intent.intent, [AgentCapability.GENERAL_CHAT]
        )

        # Search registered agents
        candidates = []
        for agent in self._agents:
            if not agent.get("is_active", True):
                continue
            # Must belong to the same product (or be a system agent)
            agent_product = agent.get("product_id")
            if agent_product and agent_product != product_id and not agent.get("is_system"):
                continue
            # Tenant scoping: system agents or matching tenant or no tenant restriction
            agent_tenant = agent.get("tenant_id")
            if agent_tenant and agent_tenant != tenant_id:
                continue

            agent_caps = {AgentCapability(c) for c in agent.get("capabilities", [])}
            matched = sum(1 for cap in required_caps if cap in agent_caps)
            if matched > 0:
                candidates.append((agent, matched / len(required_caps)))

        if candidates:
            # Pick the best match
            candidates.sort(key=lambda x: x[1], reverse=True)
            best_agent, score = candidates[0]
            return ResolvedAgent(
                agent_id=best_agent["id"],
                agent_type=best_agent.get("agent_type", "general"),
                confidence=score * intent.confidence,
                reasoning=f"Matched registered agent '{best_agent.get('name')}' "
                          f"with {score:.0%} capability overlap",
            )

        # Fallback to default agent type
        default_type = _INTENT_DEFAULT_AGENT.get(intent.intent, "general")
        return ResolvedAgent(
            agent_id=f"system:{default_type}",
            agent_type=default_type,
            confidence=intent.confidence * 0.8,
            reasoning=f"No registered agent matched — using default '{default_type}' agent",
        )

    def update_agents(self, agents: list[dict[str, Any]]) -> None:
        """Update the list of registered agents."""
        self._agents = agents
