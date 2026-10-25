import json
from datetime import datetime
from typing import Any

from streetwise.database import Database
from streetwise.log import log
from streetwise.settings import Settings, merge_settings
from streetwise.timestamps import iso_utc


async def load_settings(db: Database) -> Settings:
    """Each top-level key is one row; a missing or unreadable row falls back to the default."""
    stored: dict[str, Any] = {}
    for row in await db.all("SELECT key, value FROM settings"):
        try:
            stored[row["key"]] = json.loads(row["value"])
        except json.JSONDecodeError:
            log("settings_row_unreadable", key=row["key"])
    return merge_settings(stored)


async def save_setting(db: Database, key: str, value: Any, user_id: int, now: datetime) -> None:
    await db.run(
        """INSERT INTO settings (key, value, updated_at, updated_by) VALUES (?1, ?2, ?3, ?4)
           ON CONFLICT (key) DO UPDATE SET
             value = excluded.value, updated_at = excluded.updated_at, updated_by = excluded.updated_by""",
        key, json.dumps(value), iso_utc(now), user_id,
    )
