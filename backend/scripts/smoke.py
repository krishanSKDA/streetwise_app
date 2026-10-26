"""Checks a running Streetwise (local or live) for problems only the real runtime shows,
such as D1 nulls arriving as jsnull. Read-only: it never creates a report.

    uv run python scripts/smoke.py http://localhost:8787
    uv run python scripts/smoke.py https://streetwise.krishan-dev.workers.dev
"""

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

import jsonschema

BACKEND = Path(__file__).resolve().parent.parent
TIMEOUT_SECONDS = 15
HEADERS = {"Content-Type": "application/json", "User-Agent": "streetwise-smoke/1.0"}


def call(base: str, path: str, body: object | None = None) -> tuple[int, object]:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(base + path, data=data, headers=HEADERS, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"null")


def checks(base: str):
    status, health = call(base, "/api/health")
    yield "health answers", status == 200 and health == {"ok": True}

    status, config = call(base, "/api/config")
    yield "config has the public settings only", status == 200 and set(config) == {"city", "map", "report_types", "sizes", "metrics"}

    status, stats = call(base, "/api/stats")
    yield "stats are whole numbers", status == 200 and all(isinstance(stats[k], int) for k in ("open", "fixed_30d", "fixed_total"))

    status, chart = call(base, "/api/stats/daily")
    yield "the 30 day chart has 30 days", status == 200 and len(chart.get("days", [])) == 30

    status, forecast = call(base, "/api/stats/forecast")
    yield "the forecast covers every zone", status == 200 and len(forecast.get("zones", [])) == 6

    status, body = call(base, "/api/reports")
    reports = body.get("reports", []) if isinstance(body, dict) else []
    yield "public reports load", status == 200 and len(reports) > 0
    yield "public reports are public statuses only", all(r["status"] in ("published", "in_progress", "fixed") for r in reports)
    yield "example reports say example, not person (jsnull check)", all(
        r["decided_by"] == "example" for r in reports if r["is_example"])
    yield "no private fields in public reports", all(
        {"follow_token_hash", "confidence", "reason", "route"}.isdisjoint(r) for r in reports)

    status, _ = call(base, "/api/reports/SW-ZZZZZZ/follow?token=guess")
    yield "an unknown follow link is a 404", status == 404

    contract = json.loads((BACKEND / "contract/triage.response.schema.json").read_text(encoding="utf-8"))
    status, result = call(base, "/api/triage", {
        "id": "smoke-1", "text": "Deep pothole by the bus stop, a scooter nearly fell",
        "lat": 6.9147, "lng": 79.873, "reported_at": "2026-10-27T08:14+05:30", "photo_url": None,
    })
    try:
        jsonschema.validate(result, contract)
        valid = status == 200
    except jsonschema.ValidationError:
        valid = False
    yield "triage answers in the contract shape", valid

    status, _ = call(base, "/api/triage", {"id": "smoke-2"})
    yield "a bad triage request is a 400", status == 400

    status, _ = call(base, "/api/staff/queue")
    yield "the staff queue refuses a signed-out caller", status == 401
    status, _ = call(base, "/api/admin/settings")
    yield "admin settings refuse a signed-out caller", status == 401


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    failed = 0
    for name, passed in checks(sys.argv[1].rstrip("/")):
        print(f"{'ok  ' if passed else 'FAIL'}  {name}")
        failed += not passed
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
