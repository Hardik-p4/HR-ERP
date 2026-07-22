from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID, uuid4
from typing import Optional

@dataclass(frozen=True, kw_only=True)
class DomainEvent:
    """Base class for all Domain Events carrying event ID, creation timestamp, 
    and tracing correlation ID.
    """
    event_id: UUID = field(default_factory=uuid4)
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    correlation_id: Optional[UUID] = field(default=None)
