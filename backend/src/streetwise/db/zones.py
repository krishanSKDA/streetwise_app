import json
from datetime import datetime
from typing import Any

from streetwise.database import Database, Row
from streetwise.timestamps import iso_utc


async def list_zones(db: Database) -> list[dict[str, Any]]:
    rows = await db.all(
        "SELECT id, name, crew, polygon, status, pause_reason, paused_until FROM zones ORDER BY id"
    )
    return [{**row, "polygon": json.loads(row["polygon"])} for row in rows]


async def get_zone(db: Database, zone_id: str) -> Row | None:
    return await db.first("SELECT id, status, pause_reason, paused_until FROM zones WHERE id = ?1", zone_id)


async def count_reports_by_zone(db: Database) -> dict[str, dict[str, int]]:
    rows = await db.all(
        """SELECT zone_id,
                  SUM(status IN ('published', 'in_progress')) AS open,
                  SUM(status = 'needs_review') AS needs_review
           FROM reports GROUP BY zone_id"""
    )
    return {row["zone_id"]: {"open": int(row["open"] or 0), "needs_review": int(row["needs_review"] or 0)}
            for row in rows}


async def update_zone(db: Database, zone_id: str, change: dict[str, Any], now: datetime) -> None:
    await db.run(
        "UPDATE zones SET status = ?2, pause_reason = ?3, paused_until = ?4, updated_at = ?5 WHERE id = ?1",
        zone_id, change["status"], change["pause_reason"], change["paused_until"], iso_utc(now),
    )
