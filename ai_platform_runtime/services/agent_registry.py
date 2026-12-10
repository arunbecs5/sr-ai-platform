"""Agent registry — manages agent definitions and instantiation."""
import asyncpg
import uuid
from typing import Any

from ai_platform_core.agents.base_agent import BaseAgent, AgentConfig, AgentCapability
from ai_platform_core.agents.general_agent import GeneralAgent
from ai_platform_core.agents.knowledge_agent import KnowledgeAgent
from ai_platform_core.agents.attachment_agent import AttachmentAgent
from ai_platform_core.intelligence.context.builder import ContextBuilder
from ai_platform_core.interfaces.llm_provider import LLMProvider


# Maps agent_type strings to their concrete classes
_AGENT_CLASSES: dict[str, type[BaseAgent]] = {
    "general": GeneralAgent,
    "knowledge": KnowledgeAgent,
    "attachment": AttachmentAgent,
}


class AgentRegistry:
    """Manages agent definitions from the database and creates agent instances."""

    def __init__(self, pool: asyncpg.Pool, llm_provider: LLMProvider):
        self._pool = pool
        self._llm = llm_provider
        self._context_builder = ContextBuilder()

    async def get_agent(self, agent_id: str) -> BaseAgent:
        """Instantiate an agent by ID. Handles both system and registered agents."""
        # System agents: "system:general", "system:knowledge", etc.
        if agent_id.startswith("system:"):
            agent_type = agent_id.split(":", 1)[1]
            return self._create_system_agent(agent_type)

        # Database-registered agents
        return await self._create_registered_agent(agent_id)

    def _create_system_agent(self, agent_type: str) -> BaseAgent:
        from ai_platform_runtime.config.settings import get_settings
        settings = get_settings()

        agent_cls = _AGENT_CLASSES.get(agent_type)
        if not agent_cls:
            agent_cls = GeneralAgent

        config = agent_cls.default_config()
        # Inject platform default model if the agent config doesn't specify one
        if not config.model:
            config.model = settings.llm.default_model
        return agent_cls(config=config, llm_provider=self._llm, context_builder=self._context_builder)

    async def _create_registered_agent(self, agent_id: str) -> BaseAgent:
        async with self._pool.acquire() as conn:
            agent_row = await conn.fetchrow(
                """
                SELECT a.id, a.code, a.name, a.description, a.agent_type, a.settings
                FROM agents.ai_agents a
                WHERE a.id = $1 AND a.is_active = TRUE
                """,
                uuid.UUID(agent_id),
            )
            if not agent_row:
                raise ValueError(f"Agent {agent_id} not found or inactive")

            # Get the active version
            version_row = await conn.fetchrow(
                """
                SELECT v.id, v.version, v.system_prompt, v.model, v.temperature,
                       v.max_tokens, v.capabilities, v.config
                FROM agents.ai_agent_versions v
                WHERE v.agent_id = $1 AND v.is_active = TRUE
                ORDER BY v.created_at DESC LIMIT 1
                """,
                uuid.UUID(agent_id),
            )

        agent_type = agent_row["agent_type"]
        agent_cls = _AGENT_CLASSES.get(agent_type, GeneralAgent)

        capabilities = []
        if version_row and version_row["capabilities"]:
            for cap_str in version_row["capabilities"]:
                try:
                    capabilities.append(AgentCapability(cap_str))
                except ValueError:
                    pass

        config = AgentConfig(
            agent_id=str(agent_row["id"]),
            name=agent_row["name"],
            description=agent_row["description"] or "",
            system_prompt=version_row["system_prompt"] if version_row else "",
            model=version_row["model"] if version_row else "",
            temperature=float(version_row["temperature"]) if version_row else 0.7,
            max_tokens=version_row["max_tokens"] if version_row else 4096,
            capabilities=capabilities,
        )

        return agent_cls(config=config, llm_provider=self._llm, context_builder=self._context_builder)

    async def list_agents(
        self, product_id: str, tenant_id: str | None = None
    ) -> list[dict[str, Any]]:
        """List all active agents for a product/tenant."""
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT a.id, a.code, a.name, a.description, a.agent_type,
                       a.is_system, a.tenant_id, a.product_id,
                       v.version, v.model, v.capabilities, v.system_prompt,
                       v.temperature, v.max_tokens
                FROM agents.ai_agents a
                LEFT JOIN agents.ai_agent_versions v
                    ON v.agent_id = a.id AND v.is_active = TRUE
                WHERE a.product_id = $1 AND a.is_active = TRUE
                    AND (a.tenant_id IS NULL OR a.tenant_id = $2)
                ORDER BY a.is_system DESC, a.name ASC
                """,
                uuid.UUID(product_id),
                uuid.UUID(tenant_id) if tenant_id else None,
            )

        return [
            {
                "id": str(r["id"]),
                "code": r["code"],
                "name": r["name"],
                "description": r["description"],
                "agent_type": r["agent_type"],
                "is_system": r["is_system"],
                "version": r["version"],
                "model": r["model"],
                "capabilities": list(r["capabilities"]) if r["capabilities"] else [],
                "system_prompt": r["system_prompt"],
                "temperature": float(r["temperature"]) if r["temperature"] else 0.7,
                "max_tokens": r["max_tokens"],
            }
            for r in rows
        ]
