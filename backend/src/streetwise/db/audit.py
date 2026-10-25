"""The audit log: report changes (report_events) and admin changes (admin_events)."""

from datetime import datetime

from streetwise.database import Database, Row
from streetwise.timestamps import iso_utc

AUDIT_LIMIT = 300


async def add_admin_event(db: Database, actor_id: int, action: str, target_type: str, target_id: str,
                          old_value: str | None, new_value: str | None, at: datetime) -> None:
    await db.run(
        """INSERT INTO admin_events (actor_id, action, target_type, target_id, old_value, new_value, created_at)
           VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7)""",
        actor_id, action, target_type, target_id, old_value, new_value, iso_utc(at),
    )


async def list_audit(db: Database, *, actor_id: int | None, system_only: bool, report_id: str | None) -> list[Row]:
    """Newest first. actor_id: one person's actions; system_only: what Streetwise and
    citizens did; report_id: one report's history (admin changes have no report)."""
    return await db.all(
        """SELECT * FROM (
             SELECT e.id AS seq, e.created_at, e.actor_type, u.email AS actor, e.action, 'report' AS target_type,
                    e.report_id AS target_id, e.field, e.old_value, e.new_value, e.note
             FROM report_events e LEFT JOIN users u ON u.id = e.actor_id
             WHERE (?1 IS NULL OR e.actor_id = ?1)
               AND (?2 = 0 OR e.actor_type <> 'person')
               AND (?3 IS NULL OR e.report_id = ?3)
             UNION ALL
             SELECT a.id, a.created_at, 'person', u.email, a.action, a.target_type,
                    a.target_id, NULL, a.old_value, a.new_value, NULL
             FROM admin_events a JOIN users u ON u.id = a.actor_id
             WHERE (?1 IS NULL OR a.actor_id = ?1) AND ?2 = 0 AND ?3 IS NULL
           )
           ORDER BY created_at DESC, seq DESC  -- seq keeps events of the same moment in order
           LIMIT ?4""",
        actor_id, int(system_only), report_id, AUDIT_LIMIT,
    )
