"""Per-address rate limits with a fixed one-minute window, counted in D1."""

import hashlib
from datetime import datetime

from streetwise.database import Database
from streetwise.log import log
from streetwise.web import ApiError

WINDOW_SECONDS = 60

# One statement: start a new window or add a hit, and return the count so far.
COUNT_HIT = """
INSERT INTO rate_limits (bucket_key, window_start, hits) VALUES (?1, ?2, 1)
ON CONFLICT (bucket_key) DO UPDATE SET
  hits = CASE WHEN window_start = excluded.window_start THEN hits + 1 ELSE 1 END,
  window_start = excluded.window_start
RETURNING hits
"""


def bucket_key(bucket: str, address: str) -> str:
    # Hashed so raw IP addresses are never stored.
    return f"{bucket}:{hashlib.sha256(address.encode()).hexdigest()[:32]}"


async def enforce_rate_limit(db: Database, bucket: str, address: str, limit: int, now: datetime) -> None:
    window = int(now.timestamp()) // WINDOW_SECONDS
    row = await db.first(COUNT_HIT, bucket_key(bucket, address), window)
    hits = row["hits"] if row else 1
    if hits > limit:
        log("rate_limited", bucket=bucket, hits=hits)
        raise ApiError(429, "rate_limited", "Too many requests from this address. Try again in a minute.",
                       headers={"Retry-After": str(WINDOW_SECONDS)})
