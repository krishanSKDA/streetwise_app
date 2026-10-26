from datetime import datetime, timedelta

from streetwise.database import Database
from streetwise.timestamps import iso_utc

SERIES_DAYS = 30


async def get_city_stats(db: Database, now: datetime) -> dict[str, int]:
    since = iso_utc(now - timedelta(days=30))
    row = await db.first(
        """SELECT
             SUM(status IN ('published', 'in_progress')) AS open,
             SUM(status = 'fixed' AND fixed_at >= ?1) AS fixed_30d,
             SUM(status = 'fixed') AS fixed_total
           FROM reports""",
        since,
    ) or {}
    return {key: int(row.get(key) or 0) for key in ("open", "fixed_30d", "fixed_total")}


def _series_days(now: datetime) -> list[str]:
    today = now.date()
    return [(today - timedelta(days=offset)).isoformat() for offset in range(SERIES_DAYS - 1, -1, -1)]


async def _count_by_day(db: Database, column: str, since: str, zone: str | None) -> dict[str, int]:
    # column is "created_at" or "fixed_at", from our own code. Rejected reports are not
    # counted as reports: they were not maintenance problems.
    rows = await db.all(
        f"""SELECT substr({column}, 1, 10) AS day, COUNT(*) AS n FROM reports
            WHERE {column} >= ?1 AND status <> 'rejected' AND (?2 IS NULL OR zone_id = ?2)
            GROUP BY day""",
        since, zone,
    )
    return {row["day"]: int(row["n"]) for row in rows}


async def count_by_zone_and_day(db: Database, first_day: str, last_day: str) -> dict[tuple[str, str], int]:
    """Reports received per (zone, UTC day) between two days, inclusive. Rejected ones are not counted."""
    rows = await db.all(
        """SELECT zone_id, substr(created_at, 1, 10) AS day, COUNT(*) AS n FROM reports
           WHERE substr(created_at, 1, 10) BETWEEN ?1 AND ?2 AND status <> 'rejected'
           GROUP BY zone_id, day""",
        first_day, last_day,
    )
    return {(row["zone_id"], row["day"]): int(row["n"]) for row in rows}


async def get_daily_series(db: Database, now: datetime, zone: str | None) -> list[dict[str, object]]:
    """Reports received and reports fixed on each of the last 30 days (UTC dates), oldest first.
    Days with nothing are zeros, so the chart has no gaps."""
    days = _series_days(now)
    reported = await _count_by_day(db, "created_at", days[0], zone)
    fixed = await _count_by_day(db, "fixed_at", days[0], zone)
    return [{"date": day, "reported": reported.get(day, 0), "fixed": fixed.get(day, 0)} for day in days]
