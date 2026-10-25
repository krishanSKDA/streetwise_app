-- Per-address request counters for rate limits, one row per bucket and address.
-- The address is stored as a SHA-256 hash, never as the raw IP.
CREATE TABLE rate_limits (
  bucket_key    TEXT PRIMARY KEY,   -- "<bucket>:<hashed address>"
  window_start  INTEGER NOT NULL,   -- start of the current window, in minutes since 1970
  hits          INTEGER NOT NULL
);
