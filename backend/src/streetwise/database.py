from typing import Any, Protocol

Row = dict[str, Any]


class Database(Protocol):
    """The three calls the app makes to the database. In production this is D1
    (streetwise.cloudflare.D1Database); in tests it is SQLite with the same migrations."""

    async def all(self, sql: str, *params: Any) -> list[Row]: ...

    async def first(self, sql: str, *params: Any) -> Row | None: ...

    async def run(self, sql: str, *params: Any) -> None: ...
