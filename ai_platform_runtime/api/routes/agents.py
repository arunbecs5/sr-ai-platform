"""Agent management API endpoints."""
import uuid
import json
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Any

from ai_platform_runtime.api.middleware.auth import AuthContext, get_auth_context
from ai_platform_runtime.api.dependencies.database import get_pool

router = APIRouter(prefix="/agents", tags=["agents"])


# --- Schemas ---

class CreateAgentRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=100)
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    agent_type: str = Field(default="general", pattern="^(general|knowledge|attachment|action|workflow)$")
    system_prompt: str = Field(default="You are a helpful AI assistant.")
    model: str = Field(default="llama3.2")
    temperature: float = Field(default=0.7, ge=0, le=2)
    max_tokens: int = Field(default=4096, ge=1, le=128000)
    capabilities: list[str] = Field(default_factory=lambda: ["general_chat"])
    settings: dict[str, Any] = Field(default_factory=dict)


class UpdateAgentRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    system_prompt: str | None = None
    model: str | None = None
    temperature: float | None = Field(default=None, ge=0, le=2)
    max_tokens: int | None = Field(default=None, ge=1, le=128000)
    capabilities: list[str] | None = None
    is_active: bool | None = None


class AgentResponse(BaseModel):
    id: str
    code: str
    name: str
    description: str | None
    agent_type: str
    is_active: bool
    is_system: bool
    version: str | None
    system_prompt: str | None
    model: str | None
    temperature: float
    max_tokens: int
    capabilities: list[str]
    created_at: str


class AgentListResponse(BaseModel):
    items: list[AgentResponse]
    total: int


class TestAgentRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=8000)


class TestAgentResponse(BaseModel):
    response: str
    intent: str
    model: str | None
    prompt_tokens: int
    completion_tokens: int


# --- Routes ---

@router.post("", status_code=201)
async def create_agent(
    body: CreateAgentRequest,
    auth: AuthContext = Depends(get_auth_context),
) -> AgentResponse:
    pool = get_pool()
    async with pool.acquire() as conn:
        async with conn.transaction():
            # Create agent
            agent_row = await conn.fetchrow(
                """
                INSERT INTO agents.ai_agents
                    (product_id, tenant_id, code, name, description, agent_type)
                VALUES ($1, $2, $3, $4, $5, $6)
                RETURNING id, code, name, description, agent_type, is_active, is_system, created_at
                """,
                uuid.UUID(auth.product_id),
                uuid.UUID(auth.tenant_id),
                body.code,
                body.name,
                body.description,
                body.agent_type,
            )

            # Create initial version
            await conn.execute(
                """
                INSERT INTO agents.ai_agent_versions
                    (agent_id, version, system_prompt, model, temperature, max_tokens, capabilities)
                VALUES ($1, '1.0.0', $2, $3, $4, $5, $6)
                """,
                agent_row["id"],
                body.system_prompt,
                body.model,
                body.temperature,
                body.max_tokens,
                body.capabilities,
            )

    return AgentResponse(
        id=str(agent_row["id"]),
        code=agent_row["code"],
        name=agent_row["name"],
        description=agent_row["description"],
        agent_type=agent_row["agent_type"],
        is_active=agent_row["is_active"],
        is_system=agent_row["is_system"],
        version="1.0.0",
        system_prompt=body.system_prompt,
        model=body.model,
        temperature=body.temperature,
        max_tokens=body.max_tokens,
        capabilities=body.capabilities,
        created_at=agent_row["created_at"].isoformat(),
    )


@router.get("")
async def list_agents(
    auth: AuthContext = Depends(get_auth_context),
) -> AgentListResponse:
    from ai_platform_runtime.services.agent_registry import AgentRegistry
    from ai_platform_runtime.services.llm_gateway import LLMGateway
    pool = get_pool()
    llm = LLMGateway()
    registry = AgentRegistry(pool, llm.get_provider())
    agents = await registry.list_agents(auth.product_id, auth.tenant_id)

    items = [
        AgentResponse(
            id=a["id"],
            code=a["code"],
            name=a["name"],
            description=a["description"],
            agent_type=a["agent_type"],
            is_active=True,
            is_system=a["is_system"],
            version=a.get("version"),
            system_prompt=a.get("system_prompt"),
            model=a.get("model"),
            temperature=a.get("temperature", 0.7),
            max_tokens=a.get("max_tokens", 4096),
            capabilities=a.get("capabilities", []),
            created_at="",
        )
        for a in agents
    ]
    return AgentListResponse(items=items, total=len(items))


@router.get("/{agent_id}")
async def get_agent(
    agent_id: str,
    auth: AuthContext = Depends(get_auth_context),
) -> AgentResponse:
    pool = get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT a.id, a.code, a.name, a.description, a.agent_type,
                   a.is_active, a.is_system, a.created_at,
                   v.version, v.system_prompt, v.model, v.temperature,
                   v.max_tokens, v.capabilities
            FROM agents.ai_agents a
            LEFT JOIN agents.ai_agent_versions v
                ON v.agent_id = a.id AND v.is_active = TRUE
            WHERE a.id = $1 AND a.product_id = $2
            """,
            uuid.UUID(agent_id),
            uuid.UUID(auth.product_id),
        )
    if not row:
        raise HTTPException(status_code=404, detail="Agent not found")

    return AgentResponse(
        id=str(row["id"]),
        code=row["code"],
        name=row["name"],
        description=row["description"],
        agent_type=row["agent_type"],
        is_active=row["is_active"],
        is_system=row["is_system"],
        version=row["version"],
        system_prompt=row["system_prompt"],
        model=row["model"],
        temperature=float(row["temperature"]) if row["temperature"] else 0.7,
        max_tokens=row["max_tokens"] or 4096,
        capabilities=list(row["capabilities"]) if row["capabilities"] else [],
        created_at=row["created_at"].isoformat(),
    )


@router.put("/{agent_id}")
async def update_agent(
    agent_id: str,
    body: UpdateAgentRequest,
    auth: AuthContext = Depends(get_auth_context),
) -> AgentResponse:
    pool = get_pool()
    async with pool.acquire() as conn:
        # Verify ownership
        agent = await conn.fetchrow(
            "SELECT id FROM agents.ai_agents WHERE id = $1 AND product_id = $2",
            uuid.UUID(agent_id), uuid.UUID(auth.product_id),
        )
        if not agent:
            raise HTTPException(status_code=404, detail="Agent not found")

        # Update agent name/description if provided
        if body.name or body.description or body.is_active is not None:
            sets = []
            params: list[Any] = []
            idx = 2
            if body.name:
                sets.append(f"name = ${idx}")
                params.append(body.name)
                idx += 1
            if body.description is not None:
                sets.append(f"description = ${idx}")
                params.append(body.description)
                idx += 1
            if body.is_active is not None:
                sets.append(f"is_active = ${idx}")
                params.append(body.is_active)
                idx += 1
            sets.append("updated_at = NOW()")
            await conn.execute(
                f"UPDATE agents.ai_agents SET {', '.join(sets)} WHERE id = $1",
                uuid.UUID(agent_id), *params,
            )

        # Create new version if prompt/model/capabilities changed
        if any([body.system_prompt, body.model, body.temperature, body.max_tokens, body.capabilities]):
            # Get current version
            cur = await conn.fetchrow(
                """
                SELECT version, system_prompt, model, temperature, max_tokens, capabilities
                FROM agents.ai_agent_versions
                WHERE agent_id = $1 AND is_active = TRUE
                ORDER BY created_at DESC LIMIT 1
                """,
                uuid.UUID(agent_id),
            )
            cur_ver = cur["version"] if cur else "0.0.0"
            parts = cur_ver.split(".")
            new_ver = f"{parts[0]}.{int(parts[1]) + 1}.0"

            # Deactivate old version
            await conn.execute(
                "UPDATE agents.ai_agent_versions SET is_active = FALSE WHERE agent_id = $1",
                uuid.UUID(agent_id),
            )

            await conn.execute(
                """
                INSERT INTO agents.ai_agent_versions
                    (agent_id, version, system_prompt, model, temperature, max_tokens, capabilities)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
                """,
                uuid.UUID(agent_id),
                new_ver,
                body.system_prompt or (cur["system_prompt"] if cur else ""),
                body.model or (cur["model"] if cur else "llama3.2"),
                body.temperature if body.temperature is not None else (float(cur["temperature"]) if cur else 0.7),
                body.max_tokens or (cur["max_tokens"] if cur else 4096),
                body.capabilities or (list(cur["capabilities"]) if cur and cur["capabilities"] else []),
            )

    return await get_agent(agent_id, auth)


@router.post("/{agent_id}/test")
async def test_agent(
    agent_id: str,
    body: TestAgentRequest,
    auth: AuthContext = Depends(get_auth_context),
) -> TestAgentResponse:
    """Quick test: send a message to an agent and get a non-streaming response."""
    from ai_platform_runtime.services.agent_registry import AgentRegistry
    from ai_platform_runtime.services.llm_gateway import LLMGateway
    from ai_platform_core.agents.base_agent import AgentContext
    from ai_platform_core.intelligence.intent.detector import IntentDetector

    pool = get_pool()
    llm = LLMGateway()
    registry = AgentRegistry(pool, llm.get_provider())

    agent = await registry.get_agent(agent_id)

    # Detect intent for metadata
    detector = IntentDetector()
    intent = await detector.detect(body.message)

    ctx = AgentContext(
        conversation_id="test",
        user_id=auth.user_id,
        tenant_id=auth.tenant_id,
        product_id=auth.product_id,
        message=body.message,
    )

    response = await agent.execute(ctx)

    return TestAgentResponse(
        response=response.content,
        intent=intent.intent.value,
        model=response.metadata.get("model"),
        prompt_tokens=response.prompt_tokens,
        completion_tokens=response.completion_tokens,
    )
