"""Message bus abstraction for event-driven communication."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Awaitable
import uuid


@dataclass
class Event:
    event_type: str
    payload: dict[str, Any]
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    correlation_id: str | None = None
    tenant_id: str | None = None
    product_id: str | None = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: dict[str, str] = field(default_factory=dict)


EventHandler = Callable[[Event], Awaitable[None]]


class MessageBus(ABC):
    """Abstract message bus for publishing and consuming events."""

    @abstractmethod
    async def publish(self, queue: str, event: Event) -> None: ...

    @abstractmethod
    async def subscribe(self, queue: str, handler: EventHandler) -> None: ...

    @abstractmethod
    async def setup_queues(self, queues: list[str]) -> None: ...

    @abstractmethod
    async def setup_dead_letter(self, source_queue: str, dlq: str) -> None: ...

    @abstractmethod
    async def connect(self) -> None: ...

    @abstractmethod
    async def disconnect(self) -> None: ...
