-- Core schema for Streetwise. Timestamps are ISO 8601 strings in UTC.

CREATE TABLE zones (
  id            TEXT PRIMARY KEY,
  name          TEXT NOT NULL,
  crew          TEXT NOT NULL,
  polygon       TEXT NOT NULL,              -- JSON array of [lng, lat] points
  status        TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'paused')),
  pause_reason  TEXT,
  paused_until  TEXT,
  updated_at    TEXT NOT NULL
);

CREATE TABLE reports (
  id                 TEXT PRIMARY KEY,
  text               TEXT NOT NULL,
  lat                REAL NOT NULL,
  lng                REAL NOT NULL,
  type               TEXT,                   -- not a CHECK: types are admin-editable settings
  size               TEXT,
  priority           INTEGER CHECK (priority BETWEEN 1 AND 5),
  zone_id            TEXT REFERENCES zones (id),
  confidence         REAL CHECK (confidence BETWEEN 0 AND 1),
  reason             TEXT,
  route              TEXT CHECK (route IN ('publish', 'needs_approval', 'reject')),
  triaged_by         TEXT CHECK (triaged_by IN ('model', 'rules')),
  status             TEXT NOT NULL DEFAULT 'received' CHECK (status IN (
                       'received', 'needs_review', 'published', 'in_progress',
                       'fixed', 'rejected', 'merged')),
  merged_into        TEXT REFERENCES reports (id),
  follow_token_hash  TEXT,                   -- SHA-256 of the private follow token, never the token
  is_example         INTEGER NOT NULL DEFAULT 0,
  created_at         TEXT NOT NULL,
  updated_at         TEXT NOT NULL,
  fixed_at           TEXT
);

CREATE INDEX idx_reports_status_created ON reports (status, created_at);
CREATE INDEX idx_reports_zone_status ON reports (zone_id, status);
CREATE INDEX idx_reports_fixed_at ON reports (fixed_at);

-- Every change to a report: the audit log and the follow page timeline.
CREATE TABLE report_events (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  report_id   TEXT NOT NULL REFERENCES reports (id),
  actor_type  TEXT NOT NULL CHECK (actor_type IN ('citizen', 'system', 'person')),
  actor_id    INTEGER REFERENCES users (id),
  action      TEXT NOT NULL,
  field       TEXT,
  old_value   TEXT,
  new_value   TEXT,
  note        TEXT,
  created_at  TEXT NOT NULL
);

CREATE INDEX idx_events_report ON report_events (report_id, created_at);
CREATE INDEX idx_events_actor ON report_events (actor_id, created_at);
CREATE INDEX idx_events_created ON report_events (created_at);

CREATE TABLE users (
  id             INTEGER PRIMARY KEY AUTOINCREMENT,
  email          TEXT NOT NULL UNIQUE COLLATE NOCASE,
  password_hash  TEXT NOT NULL,
  role           TEXT NOT NULL CHECK (role IN ('staff', 'admin')),
  active         INTEGER NOT NULL DEFAULT 1,
  created_at     TEXT NOT NULL
);

-- One row per top-level key of streetwise.config.example.json, value stored as JSON.
CREATE TABLE settings (
  key         TEXT PRIMARY KEY,
  value       TEXT NOT NULL,
  updated_at  TEXT NOT NULL,
  updated_by  INTEGER REFERENCES users (id)
);
