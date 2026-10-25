"""The citizen journey end to end: report, follow, and what the public can see."""

import base64
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlparse

import pytest

from streetwise.app import handle
from streetwise.services import Services
from streetwise.web import ApiRequest
from support import FakeAi, SqliteDatabase, post_json, returns

NOW = datetime(2026, 10, 25, 12, 0, tzinfo=UTC)
IN_FORT = {"lat": 6.935, "lng": 79.85}  # zone Z-01
IN_BORELLA = {"lat": 6.9147, "lng": 79.873}  # zone Z-03, paused in the example data
JPEG_URL = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff\xe0" + b"\x00" * 60).decode()


def model_says(priority: int, kind: str = "pothole", confidence: float = 0.9) -> FakeAi:
    output = {"response": {"type": kind, "size": "medium", "priority": priority, "confidence": confidence,
                           "reason": "test"}}
    return FakeAi(returns(output))


def services(db: SqliteDatabase, ai: FakeAi | None = None) -> Services:
    return Services(db=db, ai=ai or FakeAi(), now=lambda: NOW)


async def submit(db: SqliteDatabase, ai: FakeAi, address: str = "203.0.113.7", **fields):
    body = {"text": "Deep pothole outside the post office", **IN_FORT, **fields}
    return await handle(post_json("/api/reports", body, address), services(db, ai))


def follow_request(follow_url: str) -> ApiRequest:
    url = urlparse(follow_url)
    report_id = url.path.rsplit("/", 1)[1]
    return ApiRequest("GET", f"/api/reports/{report_id}/follow", query={"token": parse_qs(url.query)["t"][0]})


async def public_ids(db: SqliteDatabase) -> set[str]:
    response = await handle(ApiRequest("GET", "/api/reports"), services(db))
    return {r["id"] for r in response.body["reports"]}


async def test_a_low_priority_report_is_published_with_a_follow_link(db: SqliteDatabase) -> None:
    response = await submit(db, model_says(priority=2))
    assert response.status == 201
    assert response.body["id"].startswith("SW-")
    assert response.body["status"] == "published"
    assert response.body["follow_url"].startswith(f"/follow/{response.body['id']}?t=")
    assert response.body["id"] in await public_ids(db)


async def test_a_high_priority_report_waits_for_a_person_and_is_not_public(db: SqliteDatabase) -> None:
    response = await submit(db, model_says(priority=5))
    assert response.body["status"] == "needs_review"
    assert response.body["id"] not in await public_ids(db)


async def test_a_not_relevant_report_is_rejected_and_not_public(db: SqliteDatabase) -> None:
    response = await submit(db, model_says(priority=1, kind="not_relevant"))
    assert response.body["status"] == "rejected"
    assert response.body["id"] not in await public_ids(db)


async def test_a_report_is_kept_when_the_model_is_down(db: SqliteDatabase) -> None:
    response = await submit(db, FakeAi())  # every model call fails
    assert response.status == 201
    report = await db.first("SELECT triaged_by FROM reports WHERE id = ?1", response.body["id"])
    assert report["triaged_by"] == "rules"


async def test_a_report_in_a_paused_zone_says_so(db: SqliteDatabase) -> None:
    response = await submit(db, model_says(priority=2), **IN_BORELLA)
    zone = response.body["zone"]
    assert (zone["id"], zone["status"], zone["pause_reason"]) == ("Z-03", "paused", "Crew on a flood call")


@pytest.mark.parametrize("fields, message", [
    ({"text": "short"}, "at least 10 characters"),
    ({"text": "x" * 501}, "500 characters or fewer"),
    ({"text": None}, "describe the problem"),
    ({"lat": None}, "place the pin"),
    ({"lat": 7.5, "lng": 80.6}, "inside the city area"),
    ({"photo": "data:image/gif;base64,R0lGODlh"}, "JPG or PNG"),
])
async def test_every_wrong_input_gets_a_clear_message(db: SqliteDatabase, fields: dict, message: str) -> None:
    response = await submit(db, FakeAi(), **fields)
    assert response.status == 400
    assert any(message in detail for detail in response.body["details"])


async def test_nothing_is_stored_for_a_refused_report(db: SqliteDatabase) -> None:
    before = await db.first("SELECT COUNT(*) AS n FROM reports")
    await submit(db, FakeAi(), text="short")
    assert await db.first("SELECT COUNT(*) AS n FROM reports") == before


async def test_reports_are_limited_per_address(db: SqliteDatabase) -> None:
    from streetwise.routes.reports import REPORTS_PER_MINUTE

    for _ in range(REPORTS_PER_MINUTE):
        assert (await submit(db, FakeAi(), text="short")).status == 400
    assert (await submit(db, FakeAi(), text="short")).status == 429
    assert (await submit(db, FakeAi(), text="short", address="198.51.100.1")).status == 400


async def test_the_follow_link_shows_each_step_with_its_time(db: SqliteDatabase) -> None:
    created = await submit(db, model_says(priority=4))
    response = await handle(follow_request(created.body["follow_url"]), services(db))
    assert response.status == 200
    steps = response.body["timeline"]
    assert [s["step"] for s in steps] == ["received", "triaged", "needs_review"]
    assert steps[1]["title"] == "Sorted as Pothole, priority 4"
    assert steps[1]["detail"] == "Decided by the AI"
    assert all(s["at"] for s in steps)


async def test_a_wrong_token_and_an_unknown_id_get_the_same_404(db: SqliteDatabase) -> None:
    created = await submit(db, model_says(priority=2))
    wrong_token = ApiRequest("GET", f"/api/reports/{created.body['id']}/follow", query={"token": "guess"})
    no_token = ApiRequest("GET", f"/api/reports/{created.body['id']}/follow")
    unknown = ApiRequest("GET", "/api/reports/SW-ZZZZZZ/follow", query={"token": "guess"})
    responses = [await handle(r, services(db)) for r in (wrong_token, no_token, unknown)]
    assert {(r.status, r.body["message"]) for r in responses} == {(404, "No report matches this link")}


async def test_a_merged_report_shows_the_main_report(db: SqliteDatabase) -> None:
    created = await submit(db, model_says(priority=2))
    await db.run("UPDATE reports SET status = 'merged', merged_into = 'p-0034' WHERE id = ?1", created.body["id"])
    response = await handle(follow_request(created.body["follow_url"]), services(db))
    assert response.body["merged_into"] == {"id": "p-0034", "status": "fixed"}


async def test_public_reports_carry_no_tokens_or_private_fields(db: SqliteDatabase) -> None:
    await submit(db, model_says(priority=2))
    reports = (await handle(ApiRequest("GET", "/api/reports"), services(db))).body["reports"]
    private = {"follow_token_hash", "confidence", "reason", "route", "reviewed_by", "merged_into"}
    assert reports and all(private.isdisjoint(report) for report in reports)


async def test_public_reports_say_who_decided_and_label_example_data(db: SqliteDatabase) -> None:
    created = await submit(db, model_says(priority=2))
    reports = {r["id"]: r for r in (await handle(ApiRequest("GET", "/api/reports"), services(db))).body["reports"]}
    assert reports[created.body["id"]]["decided_by"] == "model"
    assert reports[created.body["id"]]["is_example"] is False
    assert reports["p-0176"]["is_example"] is True  # starter pack data


async def test_public_reports_show_open_and_recently_fixed_only(db: SqliteDatabase) -> None:
    reports = (await handle(ApiRequest("GET", "/api/reports"), services(db))).body["reports"]
    assert {r["status"] for r in reports} <= {"published", "in_progress", "fixed"}
    assert len(reports) == 240  # 58 open + 182 fixed in the last 30 days of the example data


async def test_public_reports_filter_by_type_zone_and_status(db: SqliteDatabase) -> None:
    query = {"type": "street_light", "zone": "Z-01", "status": "published"}  # 5 in the example data
    reports = (await handle(ApiRequest("GET", "/api/reports", query=query), services(db))).body["reports"]
    assert len(reports) == 5
    assert all((r["type"], r["zone"], r["status"]) == ("street_light", "Z-01", "published") for r in reports)


@pytest.mark.parametrize("query", [{"type": "graffiti"}, {"zone": "Z-99"}, {"status": "needs_review"}])
async def test_unknown_filters_are_refused(db: SqliteDatabase, query: dict) -> None:
    response = await handle(ApiRequest("GET", "/api/reports", query=query), services(db))
    assert response.status == 400


async def test_a_public_photo_is_served_and_a_review_photo_needs_the_token(db: SqliteDatabase) -> None:
    public = await submit(db, model_says(priority=2), photo=JPEG_URL)
    private = await submit(db, model_says(priority=5), address="198.51.100.9", photo=JPEG_URL)
    public_photo = await handle(ApiRequest("GET", f"/api/reports/{public.body['id']}/photo"), services(db))
    private_photo = await handle(ApiRequest("GET", f"/api/reports/{private.body['id']}/photo"), services(db))
    token = parse_qs(urlparse(private.body["follow_url"]).query)["t"][0]
    with_token = await handle(ApiRequest("GET", f"/api/reports/{private.body['id']}/photo",
                                         query={"token": token}), services(db))
    assert public_photo.body["photo"] == JPEG_URL
    assert private_photo.status == 404
    assert with_token.body["photo"] == JPEG_URL


async def test_config_exposes_public_settings_only(db: SqliteDatabase) -> None:
    config = (await handle(ApiRequest("GET", "/api/config"), services(db))).body
    assert set(config) == {"city", "map", "report_types", "sizes", "metrics"}
