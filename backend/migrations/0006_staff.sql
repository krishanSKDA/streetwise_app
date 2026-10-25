-- Staff sign-in sessions. The cookie holds a random token; only its SHA-256 is stored,
-- so a database leak does not let anyone sign in as staff.
CREATE TABLE sessions (
  token_hash  TEXT PRIMARY KEY,
  user_id     INTEGER NOT NULL REFERENCES users (id),
  created_at  TEXT NOT NULL,
  expires_at  TEXT NOT NULL
);

CREATE INDEX idx_sessions_user ON sessions (user_id);

-- Admin changes that are not about one report: zones, settings and staff accounts.
-- Report changes stay in report_events; the audit log reads both.
CREATE TABLE admin_events (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  actor_id     INTEGER NOT NULL REFERENCES users (id),
  action       TEXT NOT NULL,
  target_type  TEXT NOT NULL CHECK (target_type IN ('zone', 'settings', 'user')),
  target_id    TEXT NOT NULL,
  old_value    TEXT,
  new_value    TEXT,
  created_at   TEXT NOT NULL
);

CREATE INDEX idx_admin_events_actor ON admin_events (actor_id, created_at);
CREATE INDEX idx_admin_events_created ON admin_events (created_at);

-- Counting the voices of a report (itself plus the reports merged into it).
CREATE INDEX idx_reports_merged_into ON reports (merged_into);
