-- The weekly city summary, written once a day and kept, so a visit does not cost a model
-- call. Each sentence is stored with the report ids it is based on.
CREATE TABLE summaries (
  period_end  TEXT PRIMARY KEY,   -- the last day covered: a UTC date, yesterday when written
  body        TEXT NOT NULL,      -- JSON: [{"text": "...", "report_ids": ["SW-…", …]}, …]
  written_by  TEXT NOT NULL CHECK (written_by IN ('model', 'rules')),
  created_at  TEXT NOT NULL
);
