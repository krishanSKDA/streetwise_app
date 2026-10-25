-- Photos are kept in D1, the only storage the brief's free plan stack includes.
-- A D1 row holds at most about 2 MB, and a 5 MB photo is about 6.7 MB as base64,
-- so the base64 text is split into chunks of at most 1,000,000 characters.
ALTER TABLE reports ADD COLUMN photo_mime TEXT;          -- NULL when there is no photo

CREATE TABLE report_photos (
  report_id  TEXT NOT NULL REFERENCES reports (id),
  chunk      INTEGER NOT NULL,
  data       TEXT NOT NULL,
  PRIMARY KEY (report_id, chunk)
);

-- Who approved, edited or rejected the report, so the UI can say a person decided.
ALTER TABLE reports ADD COLUMN reviewed_by INTEGER REFERENCES users (id);
ALTER TABLE reports ADD COLUMN reviewed_at TEXT;
