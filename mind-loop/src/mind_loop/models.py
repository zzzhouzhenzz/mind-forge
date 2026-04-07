"""Data models for mind-loop queue management."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class QueueStatus(Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    DONE = "done"
    FAILED = "failed"


@dataclass
class QueueItem:
    """A link in the processing queue."""
    url: str
    tags: list[str] = field(default_factory=list)
    status: QueueStatus = QueueStatus.PENDING
    error: str = ""
    id: int | None = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def __post_init__(self):
        if not self.url:
            raise ValueError("URL cannot be empty")
