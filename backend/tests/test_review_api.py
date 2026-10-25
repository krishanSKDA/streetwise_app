"""Staff clear the queue and close the loop: queue, review actions, events and the audit log."""

from datetime import timedelta
from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest

from streetwise.app import handle
from streetwise.db.reports import update_report
from streetwise.web import ApiRequest
from support import NOW, SqliteDatabase, call, make_services, new_report, signed_in

POTHOLE = "Deep pothole outside the post office, cars swerving"
SAME_POTHOLE = "Big pothole at the post office, cars swerving around it"


async def staff_call(db: SqliteDatabase, session: str, method: str, path: str, body: Any = None, **query: str):
    return await handle(call(method, path, session=session, body=body, query=query or None), make_services(db))


async def act(db: SqliteDatabase, session: str, report_id: str, action: str, body: dict | None = None):
    return await staff_call(db, session, "POST", f"/api/staff/reports/{report_id}/{action}", body or {})


async def queue_items(db: SqliteDatabase, session: str) -> dict[str, dict]:
    response = await staff_call(db, session, "GET", "/api/staff/queue")
    return {item["id"]: item for item in response.body["items"]}


async def public_ids(db: SqliteDatabase) -> set[str]:
    response = await handle(ApiRequest("GET", "/api/reports"), make_services(db))
    return {r["id"] for r in response.body["reports"]}


async def follow(db: SqliteDatabase, created: dict) -> dict:
    url = urlparse(created["follow_url"])
    request = ApiRequest("GET", f"/api/reports/{created['id']}/follow", query={"token": parse_qs(url.query)["t"][0]})
    return (await handle(request, make_services(db))).body


@pytest.fixture
async def staff(db: SqliteDatabase) -> str:
    return await signed_in(db, "staff")


async def test_the_queue_lists_what_needs_a_person_with_a_reason_each(db: SqliteDatabase, staff: str) -> None:
    urgent = await new_report(db, priority=5)
    unsure = await new_report(db, priority=2, confidence=0.4, text="Something odd by the canal, not sure what")
    junk = await new_report(db, priority=1, kind="not_relevant", text="Please add more buses to my route")
    published = await new_report(db, priority=2, text="Street light flickering on a quiet lane", lat=6.91, lng=79.88)

    response = await staff_call(db, staff, "GET", "/api/staff/queue")
    items = {item["id"]: item for item in response.body["items"]}
    assert items[urgent["id"]]["reasons"] == ["high_priority"]
    assert items[unsure["id"]]["reasons"] == ["low_confidence"]
    assert items[junk["id"]]["reasons"] == ["not_relevant"]
    assert published["id"] not in items
    assert response.body["counts"] == {"high_priority": 1, "low_confidence": 1, "not_relevant": 1,
                                       "possible_duplicate": 0}


async def test_the_queue_is_sorted_by_priority_then_age(db: SqliteDatabase, staff: str) -> None:
    older_p4 = await new_report(db, priority=4, now=NOW - timedelta(hours=2))
    p5 = await new_report(db, priority=5, text="Live wires hanging over the footpath", lat=6.92, lng=79.86)
    newer_p4 = await new_report(db, priority=4, text="Open drain by the school gate", lat=6.90, lng=79.87)
    assert list(await queue_items(db, staff)) == [p5["id"], older_p4["id"], newer_p4["id"]]


async def test_a_published_report_like_an_older_open_one_is_offered_as_a_duplicate(db: SqliteDatabase,
                                                                                    staff: str) -> None:
    first = await new_report(db, priority=2, text=POTHOLE, now=NOW - timedelta(hours=1))
    second = await new_report(db, priority=2, text=SAME_POTHOLE, lat=6.9352, lng=79.8501)
    items = await queue_items(db, staff)
    assert first["id"] not in items  # the first report is not a duplicate of the second
    assert items[second["id"]]["reasons"] == ["possible_duplicate"]
    assert items[second["id"]]["duplicate_of"] == [first["id"]]
    assert second["id"] in await public_ids(db)  # it passed the rules, so it stays public meanwhile


async def test_the_review_screen_has_the_ai_decision_duplicates_and_history(db: SqliteDatabase, staff: str) -> None:
    first = await new_report(db, priority=2, text=POTHOLE, now=NOW - timedelta(hours=1))
    second = await new_report(db, priority=5, text=SAME_POTHOLE, lat=6.9352, lng=79.8501)
    response = await staff_call(db, staff, "GET", f"/api/staff/reports/{second['id']}")
    body = response.body
    assert body["report"]["confidence"] == 0.9 and body["report"]["reason"] == "test"
    assert "follow_token_hash" not in body["report"]
    assert [d["id"] for d in body["duplicates"]] == [first["id"]]
    assert body["reasons"] == ["high_priority", "possible_duplicate"]
    assert [e["action"] for e in body["events"]] == ["received", "triaged", "status"]


async def test_approving_publishes_it_and_says_a_person_decided(db: SqliteDatabase, staff: str) -> None:
    created = await new_report(db, priority=5)
    response = await act(db, staff, created["id"], "approve", {"priority": 4})
    assert response.body == {"id": created["id"], "status": "published"}
    public = (await handle(ApiRequest("GET", "/api/reports"), make_services(db))).body["reports"]
    report = next(r for r in public if r["id"] == created["id"])
    assert (report["priority"], report["decided_by"]) == (4, "person")
    steps = [(s["step"], s["detail"]) for s in (await follow(db, created))["timeline"]]
    assert steps[-2:] == [("edited", "By a staff member"), ("published", "By a staff member")]
    assert created["id"] not in await queue_items(db, staff)


async def test_rejecting_needs_a_reason_and_the_citizen_sees_it(db: SqliteDatabase, staff: str) -> None:
    created = await new_report(db, priority=5)
    assert (await act(db, staff, created["id"], "reject", {"reason": ""})).status == 400
    response = await act(db, staff, created["id"], "reject", {"reason": "Private land, not a city road"})
    assert response.body["status"] == "rejected"
    assert created["id"] not in await public_ids(db)
    last = (await follow(db, created))["timeline"][-1]
    assert (last["step"], last["detail"]) == ("rejected", "Private land, not a city road")


async def test_a_not_relevant_report_can_be_restored_by_a_person(db: SqliteDatabase, staff: str) -> None:
    created = await new_report(db, priority=1, kind="not_relevant", text="Bin lid broken at the bus stand")
    response = await act(db, staff, created["id"], "approve", {"type": "rubbish"})
    assert response.body["status"] == "published"
    assert created["id"] in await public_ids(db)


async def test_merging_makes_one_report_with_more_voices(db: SqliteDatabase, staff: str) -> None:
    main = await new_report(db, priority=2, text=POTHOLE, now=NOW - timedelta(hours=1))
    duplicate = await new_report(db, priority=2, text=SAME_POTHOLE, lat=6.9352, lng=79.8501)
    response = await act(db, staff, duplicate["id"], "merge", {"into": main["id"]})
    assert response.body == {"id": duplicate["id"], "status": "merged", "merged_into": main["id"]}

    public = {r["id"]: r for r in (await handle(ApiRequest("GET", "/api/reports"), make_services(db))).body["reports"]}
    assert duplicate["id"] not in public
    assert public[main["id"]]["voices"] == 2
    assert (await follow(db, duplicate))["merged_into"] == {"id": main["id"], "status": "published"}


async def test_reports_already_merged_follow_their_main_report(db: SqliteDatabase, staff: str) -> None:
    a = await new_report(db, priority=2, text="Pothole one", lat=6.930, lng=79.850)
    b = await new_report(db, priority=2, text="Pothole two", lat=6.931, lng=79.851)
    c = await new_report(db, priority=2, text="Pothole three", lat=6.932, lng=79.852)
    await act(db, staff, c["id"], "merge", {"into": b["id"]})
    await act(db, staff, b["id"], "merge", {"into": a["id"]})
    merged = await db.all("SELECT id FROM reports WHERE merged_into = ?1 ORDER BY id", a["id"])
    assert {row["id"] for row in merged} == {b["id"], c["id"]}


@pytest.mark.parametrize("into, status", [("self", 400), ("SW-NOPE00", 400), ("p-0034", 409), ("", 400)])
async def test_a_merge_needs_another_open_report(db: SqliteDatabase, staff: str, into: str, status: int) -> None:
    created = await new_report(db, priority=5)
    target = created["id"] if into == "self" else into  # p-0034 is fixed in the example data
    assert (await act(db, staff, created["id"], "merge", {"into": target})).status == status


async def test_in_progress_then_fixed_moves_the_public_totals(db: SqliteDatabase, staff: str) -> None:
    created = await new_report(db, priority=2)
    before = (await handle(ApiRequest("GET", "/api/stats"), make_services(db))).body
    assert (await act(db, staff, created["id"], "in-progress")).body["status"] == "in_progress"
    assert (await act(db, staff, created["id"], "fixed")).body["status"] == "fixed"
    after = (await handle(ApiRequest("GET", "/api/stats"), make_services(db))).body
    assert after["open"] == before["open"] - 1
    assert after["fixed_30d"] == before["fixed_30d"] + 1
    assert after["fixed_total"] == before["fixed_total"] + 1
    public = (await handle(ApiRequest("GET", "/api/reports"), make_services(db))).body["reports"]
    report = next(r for r in public if r["id"] == created["id"])
    assert (report["status"], report["decided_by"]) == ("fixed", "model")  # marking progress is not a review


@pytest.mark.parametrize("action", ["fixed", "in-progress"])
async def test_a_report_waiting_for_a_person_cannot_be_marked_done(db: SqliteDatabase, staff: str,
                                                                   action: str) -> None:
    created = await new_report(db, priority=5)
    response = await act(db, staff, created["id"], action)
    assert response.status == 409
    assert created["id"] not in await public_ids(db)


async def test_an_edit_with_a_bad_value_is_refused(db: SqliteDatabase, staff: str) -> None:
    created = await new_report(db, priority=2)
    response = await act(db, staff, created["id"], "edit", {"priority": 9, "type": "graffiti"})
    assert response.status == 400
    assert len(response.body["details"]) == 2


async def test_a_change_after_someone_else_acted_is_refused(db: SqliteDatabase) -> None:
    created = await new_report(db, priority=5)
    assert await update_report(db, created["id"], "needs_review", {"status": "published"})
    assert not await update_report(db, created["id"], "needs_review", {"status": "rejected"})


async def test_the_audit_log_says_who_did_what_newest_first(db: SqliteDatabase, staff: str) -> None:
    admin = await signed_in(db, "admin")
    first = await new_report(db, priority=5)
    second = await new_report(db, priority=5, text="Live wires hanging over the footpath", lat=6.92, lng=79.86)
    await act(db, staff, first["id"], "approve")
    await handle(call("POST", f"/api/staff/reports/{second['id']}/reject", session=admin,
                      body={"reason": "Already reported by phone"}), make_services(db, now=NOW + timedelta(minutes=5)))

    entries = (await staff_call(db, admin, "GET", "/api/admin/audit")).body["entries"]
    assert (entries[0]["actor"], entries[0]["target_id"], entries[0]["new_value"]) == (
        "admin@example.test", second["id"], "rejected")
    by_staff = (await staff_call(db, admin, "GET", "/api/admin/audit", actor="1")).body["entries"]
    assert {e["actor"] for e in by_staff} == {"staff@example.test"}
    one_report = (await staff_call(db, admin, "GET", "/api/admin/audit", report=first["id"])).body["entries"]
    assert {e["target_id"] for e in one_report} == {first["id"]}
    assert [e["action"] for e in one_report] == ["status", "status", "triaged", "received"]
