import json
from datetime import datetime
from typing import Any

from streetwise.database import Database, Row
from streetwise.timestamps import iso_utc

PUBLIC = "status IN ('published', 'in_progress', 'fixed')"


async def list_reported_between(db: Database, first_day: str, last_day: str) -> list[Row]:
    """Public reports received in the week. Nothing that still needs a person."""
    return await db.all(
        f"""SELECT id, type, priority, zone_id AS zone, status, created_at FROM reports
            WHERE {PUBLIC} AND substr(created_at, 1, 10) BETWEEN ?1 AND ?2 ORDER BY created_at""",
        first_day, last_day,
    )


async def list_fixed_between(db: Database, first_day: str, last_day: str) -> list[Row]:
    return await db.all(
        """SELECT id FROM reports
           WHERE status = 'fixed' AND substr(fixed_at, 1, 10) BETWEEN ?1 AND ?2 ORDER BY fixed_at""",
        first_day, last_day,
    )


async def get_summary(db: Database, period_end: str) -> Row | None:
    row = await db.first("SELECT body, written_by FROM summaries WHERE period_end = ?1", period_end)
    return {**row, "body": json.loads(row["body"])} if row else None


async def save_summary(db: Database, period_end: str, sentences: list[Any], written_by: str, now: datetime) -> None:
    # Two first visits at once may both write; the first one is kept.
    await db.run(
        "INSERT OR IGNORE INTO summaries (period_end, body, written_by, created_at) VALUES (?1, ?2, ?3, ?4)",
        period_end, json.dumps(sentences), written_by, iso_utc(now),
    )
