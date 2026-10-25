from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Callable

from streetwise.database import Database
from streetwise.staff.passwords import Pbkdf2, hashlib_pbkdf2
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
    # main.py passes Web Crypto: the Workers runtime has no hashlib.pbkdf2_hmac.
    pbkdf2: Pbkdf2 = field(default=hashlib_pbkdf2)
