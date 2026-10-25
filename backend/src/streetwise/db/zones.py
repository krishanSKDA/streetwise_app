import json
from typing import Any

from streetwise.database import Database


async def list_zones(db: Database) -> list[dict[str, Any]]:
    rows = await db.all(
        "SELECT id, name, crew, polygon, status, pause_reason, paused_until FROM zones ORDER BY id"
    )
    return [{**row, "polygon": json.loads(row["polygon"])} for row in rows]
