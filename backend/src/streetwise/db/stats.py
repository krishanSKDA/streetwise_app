from datetime import datetime, timedelta

from streetwise.database import Database
from streetwise.timestamps import iso_utc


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
