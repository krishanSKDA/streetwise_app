"""Test doubles: SQLite with the real migrations in place of D1, and a scripted model.
Also helpers for signed-in requests and for creating reports through the real API."""

import itertools
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Awaitable, Callable

from streetwise.app import handle
from streetwise.database import Row
from streetwise.services import Services
from streetwise.staff.passwords import hash_password, hashlib_pbkdf2
from streetwise.web import ApiRequest, ApiResponse

BACKEND = Path(__file__).resolve().parent.parent
MIGRATIONS = BACKEND / "migrations"


class SqliteDatabase:
    """The Database protocol on in-memory SQLite. D1 is SQLite, so the same SQL runs."""

    def __init__(self) -> None:
        self.connection = sqlite3.connect(":memory:", isolation_level=None)
        self.connection.row_factory = lambda cursor, row: {
            column[0]: value for column, value in zip(cursor.description, row)
        }
        for migration in sorted(MIGRATIONS.glob("*.sql")):
            self.connection.executescript(migration.read_text(encoding="utf-8"))

    async def all(self, sql: str, *params: Any) -> list[Row]:
        return self.connection.execute(sql, params).fetchall()

    async def first(self, sql: str, *params: Any) -> Row | None:
        return self.connection.execute(sql, params).fetchone()

    async def run(self, sql: str, *params: Any) -> None:
        self.connection.execute(sql, params)


Step = Callable[[], Awaitable[Any]]


class FakeAi:
    """Plays one scripted step per call: return an output, raise, or hang."""

    def __init__(self, *steps: Step) -> None:
        self.steps = list(steps)
        self.calls: list[str] = []

    async def run(self, model: str, inputs: dict[str, Any]) -> Any:
        self.calls.append(model)
        if not self.steps:
            raise AssertionError("the model was called more times than scripted")
        return await self.steps.pop(0)()


def returns(output: Any) -> Step:
    async def step() -> Any:
        return output
    return step


def raises(error: Exception) -> Step:
    async def step() -> Any:
        raise error
    return step


def hangs() -> Step:
    async def step() -> Any:
        import asyncio
        await asyncio.Event().wait()
    return step


def post_json(path: str, body: Any, address: str = "203.0.113.7") -> ApiRequest:
    return ApiRequest(
        method="POST",
        path=path,
        headers={"content-type": "application/json", "cf-connecting-ip": address},
        body=body if isinstance(body, str) else json.dumps(body),
    )


def load_json(relative: str) -> Any:
    return json.loads((BACKEND / relative).read_text(encoding="utf-8"))


NOW = datetime(2026, 10, 25, 12, 0, tzinfo=UTC)
TEST_PASSWORD = "correct horse battery"  # exists only in the in-memory test database
FAST_ITERATIONS = 1_000  # real hashes use 100,000; the tests need the same code, not the cost
_addresses = itertools.count(1)


def make_services(db: SqliteDatabase, ai: FakeAi | None = None, now: datetime = NOW) -> Services:
    return Services(db=db, ai=ai or FakeAi(), now=lambda: now)


async def add_user(db: SqliteDatabase, email: str, role: str, password: str = TEST_PASSWORD) -> int:
    password_hash = await hash_password(password, hashlib_pbkdf2, iterations=FAST_ITERATIONS)
    row = await db.first(
        "INSERT INTO users (email, password_hash, role, created_at) VALUES (?1, ?2, ?3, ?4) RETURNING id",
        email, password_hash, role, NOW.isoformat(),
    )
    return row["id"]


def call(method: str, path: str, *, session: str | None = None, body: Any = None,
         query: dict[str, str] | None = None, address: str = "203.0.113.7") -> ApiRequest:
    headers = {"cf-connecting-ip": address}
    if session:
        headers["cookie"] = f"sw_session={session}"
    if body is not None:
        headers["content-type"] = "application/json"
    return ApiRequest(method, path, query=query or {}, headers=headers,
                      body=json.dumps(body) if body is not None else "")


def session_from(response: ApiResponse) -> str:
    return response.headers["Set-Cookie"].split(";")[0].split("=", 1)[1]


async def signed_in(db: SqliteDatabase, role: str, email: str | None = None) -> str:
    """Creates an account with this role, signs it in and returns the session token."""
    email = email or f"{role}@example.test"
    await add_user(db, email, role)
    response = await handle(call("POST", "/api/auth/signin", body={"email": email, "password": TEST_PASSWORD}),
                            make_services(db))
    assert response.status == 200, response.body
    return session_from(response)


async def new_report(db: SqliteDatabase, *, priority: int = 2, kind: str = "pothole", confidence: float = 0.9,
                     text: str = "Deep pothole outside the post office", lat: float = 6.935, lng: float = 79.85,
                     now: datetime = NOW) -> dict[str, Any]:
    """A citizen report through POST /api/reports, with the model's answer scripted."""
    output = {"response": {"type": kind, "size": "medium", "priority": priority, "confidence": confidence,
                           "reason": "test"}}
    request = post_json("/api/reports", {"text": text, "lat": lat, "lng": lng},
                        address=f"198.51.100.{next(_addresses)}")
    response = await handle(request, make_services(db, FakeAi(returns(output)), now))
    assert response.status == 201, response.body
    return response.body
