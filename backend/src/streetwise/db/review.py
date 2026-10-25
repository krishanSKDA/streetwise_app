"""Reads for the staff queue and the review screen."""

from streetwise.database import Database, Row

REVIEW_COLUMNS = """id, text, lat, lng, type, size, priority, zone_id AS zone, confidence, reason, route,
  triaged_by, status, created_at, is_example, photo_mime IS NOT NULL AS has_photo"""


async def list_queue_candidates(db: Database, recent_since: str) -> list[Row]:
    """Waiting for a person; rejected by the rules and not yet checked; or published
    recently and not yet checked (kept only if it looks like a duplicate).
    Most urgent first, then oldest first."""
    return await db.all(
        f"""SELECT {REVIEW_COLUMNS} FROM reports
            WHERE status = 'needs_review'
               OR (status = 'rejected' AND reviewed_by IS NULL)
               OR (status = 'published' AND reviewed_by IS NULL AND is_example = 0 AND created_at >= ?1)
            ORDER BY priority DESC, created_at""",
        recent_since,
    )


async def list_open_reports(db: Database) -> list[Row]:
    """Reports a new one could be a duplicate of, and could be merged into."""
    return await db.all(
        """SELECT id, text, lat, lng, type, priority, status, zone_id AS zone, created_at FROM reports
           WHERE status IN ('needs_review', 'published', 'in_progress')"""
    )
