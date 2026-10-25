"""The app end to end: real routes, real migrations on SQLite, a scripted model."""

from datetime import UTC, datetime

import jsonschema

from streetwise.app import handle
from streetwise.services import Services
from streetwise.web import ApiRequest
from support import FakeAi, SqliteDatabase, load_json, post_json, returns

NOW = datetime(2026, 10, 25, 12, 0, tzinfo=UTC)
CONTRACT_EXAMPLE = {
    "id": "r-0412",
    "text": "Deep pothole by the bus stop, a scooter nearly fell",
    "lat": 6.9147,
    "lng": 79.873,
    "reported_at": "2026-10-27T08:14:00+05:30",
    "photo_url": None,
}
MODEL_SAYS = {"response": {"type": "pothole", "size": "medium", "priority": 4, "confidence": 0.82,
                           "reason": "Road damage at a bus stop, near accident reported"}}


def services(db: SqliteDatabase, ai: FakeAi | None = None) -> Services:
    return Services(db=db, ai=ai or FakeAi(), now=lambda: NOW)


async def test_health(db: SqliteDatabase) -> None:
    response = await handle(ApiRequest("GET", "/api/health"), services(db))
    assert (response.status, response.body) == (200, {"ok": True})


async def test_stats_count_the_example_data(db: SqliteDatabase) -> None:
    response = await handle(ApiRequest("GET", "/api/stats"), services(db))
    assert response.body == {"open": 58, "fixed_30d": 182, "fixed_total": 182}


async def test_zones_include_the_paused_zone(db: SqliteDatabase) -> None:
    zones = (await handle(ApiRequest("GET", "/api/zones"), services(db))).body["zones"]
    assert [z["id"] for z in zones] == ["Z-01", "Z-02", "Z-03", "Z-04", "Z-05", "Z-06"]
    assert zones[2]["status"] == "paused"


async def test_unknown_paths_and_wrong_methods_get_json_errors(db: SqliteDatabase) -> None:
    missing = await handle(ApiRequest("GET", "/api/nope"), services(db))
    wrong_method = await handle(ApiRequest("GET", "/api/triage"), services(db))
    assert (missing.status, missing.body["error"]) == (404, "not_found")
    assert (wrong_method.status, wrong_method.body["error"]) == (405, "method_not_allowed")


async def test_triage_answers_the_contract_example_in_the_contract_shape(db: SqliteDatabase) -> None:
    response = await handle(post_json("/api/triage", CONTRACT_EXAMPLE), services(db, FakeAi(returns(MODEL_SAYS))))
    assert response.status == 200
    jsonschema.validate(response.body, load_json("contract/triage.response.schema.json"))
    assert response.body["zone"] == "Z-03"
    assert response.body["route"] == "needs_approval"
    assert response.body["triaged_by"] == "model"


async def test_triage_never_stores_a_report(db: SqliteDatabase) -> None:
    before = await db.first("SELECT COUNT(*) AS n FROM reports")
    await handle(post_json("/api/triage", CONTRACT_EXAMPLE), services(db, FakeAi(returns(MODEL_SAYS))))
    assert await db.first("SELECT COUNT(*) AS n FROM reports") == before


async def test_triage_bad_requests_get_400_json_never_a_crash(db: SqliteDatabase) -> None:
    for body in ["{bad", "[1]", "null", {}, {**CONTRACT_EXAMPLE, "lat": "north"}]:
        response = await handle(post_json("/api/triage", body), services(db))
        assert response.status == 400, body
        assert response.body["error"] in ("invalid_json", "invalid_request")


async def test_triage_refuses_oversized_bodies(db: SqliteDatabase) -> None:
    response = await handle(post_json("/api/triage", {**CONTRACT_EXAMPLE, "text": "x" * 20_000}), services(db))
    assert response.status == 413


async def test_triage_still_answers_when_the_model_is_down(db: SqliteDatabase) -> None:
    ai = FakeAi()  # any call raises: the model is "switched off"
    response = await handle(post_json("/api/triage", CONTRACT_EXAMPLE), services(db, ai))
    assert response.status == 200
    assert response.body["triaged_by"] == "rules"


async def test_triage_rate_limits_one_address_but_not_another(db: SqliteDatabase) -> None:
    from streetwise.routes.triage import TRIAGE_CALLS_PER_MINUTE

    bad_body = "{bad"  # cheapest request: refused after the rate limit check
    for _ in range(TRIAGE_CALLS_PER_MINUTE):
        assert (await handle(post_json("/api/triage", bad_body), services(db))).status == 400
    limited = await handle(post_json("/api/triage", bad_body), services(db))
    other = await handle(post_json("/api/triage", bad_body, address="198.51.100.1"), services(db))
    assert (limited.status, limited.headers.get("Retry-After")) == (429, "60")
    assert other.status == 400


async def test_rate_limit_stores_hashed_addresses_only(db: SqliteDatabase) -> None:
    await handle(post_json("/api/triage", "{bad", address="203.0.113.7"), services(db))
    rows = await db.all("SELECT bucket_key FROM rate_limits")
    assert rows and all("203.0.113.7" not in row["bucket_key"] for row in rows)
