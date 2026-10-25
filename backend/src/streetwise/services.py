from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Callable

from streetwise.database import Database
from streetwise.triage.types import AiRunner


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass
class Services:
    """What a route may use. Built from the Worker's bindings in main.py, or from
    SQLite and a fake model in the tests."""

    db: Database
    ai: AiRunner
    now: Callable[[], datetime] = field(default=utc_now)
