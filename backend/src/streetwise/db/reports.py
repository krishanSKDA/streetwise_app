from datetime import datetime, timedelta
from typing import Any

from streetwise.database import Database, Row
from streetwise.reports.photos import split_chunks
from streetwise.reports.status import FIXED_SHOWN_FOR_DAYS
from streetwise.timestamps import iso_utc

PUBLIC_COLUMNS = """id, text, lat, lng, type, size, priority, zone_id AS zone, status, created_at, fixed_at,
  triaged_by, is_example, reviewed_by, photo_mime IS NOT NULL AS has_photo"""


async def insert_report(db: Database, report: dict[str, Any]) -> None:
    # Column names come from our own code (routes/reports.py), never from the request.
    columns = ", ".join(report)
    placeholders = ", ".join(f"?{i}" for i in range(1, len(report) + 1))
    await db.run(f"INSERT INTO reports ({columns}) VALUES ({placeholders})", *report.values())


async def add_event(db: Database, report_id: str, actor_type: str, action: str, at: datetime, *,
                    actor_id: int | None = None, field: str | None = None, old_value: str | None = None,
                    new_value: str | None = None, note: str | None = None) -> None:
    await db.run(
        """INSERT INTO report_events (report_id, actor_type, actor_id, action, field, old_value, new_value, note, created_at)
           VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9)""",
        report_id, actor_type, actor_id, action, field, old_value, new_value, note, iso_utc(at),
    )


async def save_photo(db: Database, report_id: str, base64_data: str) -> None:
    for index, chunk in enumerate(split_chunks(base64_data)):
        await db.run("INSERT INTO report_photos (report_id, chunk, data) VALUES (?1, ?2, ?3)", report_id, index, chunk)


async def load_photo(db: Database, report_id: str) -> str:
    rows = await db.all("SELECT data FROM report_photos WHERE report_id = ?1 ORDER BY chunk", report_id)
    return "".join(row["data"] for row in rows)


async def list_public_reports(db: Database, now: datetime, *, type: str | None = None,
                              zone: str | None = None, status: str | None = None) -> list[Row]:
    """Open reports and reports fixed in the last 30 days. Nothing that needs a person."""
    fixed_since = iso_utc(now - timedelta(days=FIXED_SHOWN_FOR_DAYS))
    return await db.all(
        f"""SELECT {PUBLIC_COLUMNS} FROM reports
            WHERE (status IN ('published', 'in_progress') OR (status = 'fixed' AND fixed_at >= ?1))
              AND (?2 IS NULL OR type = ?2)
              AND (?3 IS NULL OR zone_id = ?3)
              AND (?4 IS NULL OR status = ?4)
            ORDER BY created_at DESC
            LIMIT 1000""",
        fixed_since, type, zone, status,
    )


async def get_report(db: Database, report_id: str) -> Row | None:
    return await db.first("SELECT * FROM reports WHERE id = ?1", report_id)


async def list_events(db: Database, report_id: str) -> list[Row]:
    return await db.all(
        """SELECT actor_type, action, field, old_value, new_value, note, created_at
           FROM report_events WHERE report_id = ?1 ORDER BY created_at, id""",
        report_id,
    )
