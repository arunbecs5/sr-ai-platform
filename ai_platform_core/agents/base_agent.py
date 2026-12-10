"""Base agent interface for all AI agents."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, AsyncIterator

from ai_platform_core.interfaces.llm_provider import LLMStreamChunk


class AgentCapability(str, Enum):
    GENERAL_CHAT = "general_chat"
    KNOWLEDGE_RETRIEVAL = "knowledge_retrieval"
    ATTACHMENT_QA = "attachment_qa"
    TOOL_EXECUTION = "tool_execution"
    WORKFLOW_EXECUTION = "workflow_execution"


@dataclass
class AgentConfig:
    agent_id: str
    name: str
    version: str = "1.0.0"
    description: str = ""
    system_prompt: str = ""
    model: str = ""
    capabilities: list[AgentCapability] = field(default_factory=list)
    max_tokens: int = 4096
    temperature: float = 0.7
    tools: list[str] = field(default_factory=list)
    knowledge_bases: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentContext:
    conversation_id: str
    user_id: str
    tenant_id: str
    product_id: str
    message: str
    history: list[dict[str, Any]] = field(default_factory=list)
    attachments: list[dict[str, Any]] = field(default_factory=list)
    knowledge_context: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentResponse:
    content: str
    citations: list[dict[str, Any]] = field(default_factory=list)
    tool_results: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    prompt_tokens: int = 0
    completion_tokens: int = 0


class BaseAgent(ABC):
    """Base class for all AI agents."""

    def __init__(self, config: AgentConfig):
        self._config = config

    @property
    def config(self) -> AgentConfig:
        return self._config

    @abstractmethod
    async def execute(self, context: AgentContext) -> AgentResponse: ...

    @abstractmethod
    async def stream(self, context: AgentContext) -> AsyncIterator[LLMStreamChunk]: ...

    def has_capability(self, capability: AgentCapability) -> bool:
        return capability in self._config.capabilities
