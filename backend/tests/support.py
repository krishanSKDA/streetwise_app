"""Test doubles: SQLite with the real migrations in place of D1, and a scripted model."""

import json
import sqlite3
from pathlib import Path
from typing import Any, Awaitable, Callable

from streetwise.database import Row
from streetwise.web import ApiRequest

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
