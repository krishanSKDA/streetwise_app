-- The example config allows 8 s per model attempt, but the contract allows 10 s in total.
-- A normal answer takes about 2 s, so 4.5 s per attempt leaves room for one retry
-- inside the 8.5 s triage budget instead of spending it all on one hung call.
UPDATE settings
SET value = json_set(value, '$.model_timeout_ms', 4500), updated_at = '2026-10-25T00:00:00.000Z'
WHERE key = 'triage';
