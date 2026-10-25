import json
from typing import Any

from streetwise.database import Database
from streetwise.log import log
from streetwise.settings import Settings, merge_settings


async def load_settings(db: Database) -> Settings:
    """Each top-level key is one row; a missing or unreadable row falls back to the default."""
    stored: dict[str, Any] = {}
    for row in await db.all("SELECT key, value FROM settings"):
        try:
            stored[row["key"]] = json.loads(row["value"])
        except json.JSONDecodeError:
            log("settings_row_unreadable", key=row["key"])
    return merge_settings(stored)
