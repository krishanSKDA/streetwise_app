"""An admin runs the city: zones, settings and staff accounts, with no code change or redeploy."""

import json
from typing import Any

import pytest

from streetwise.app import handle
from streetwise.web import ApiRequest
from support import TEST_PASSWORD, SqliteDatabase, call, make_services, new_report, session_from, signed_in

PAUSE = {"status": "paused", "pause_reason": "Crew moved to a flood", "paused_until": "2026-11-02"}


async def admin_call(db: SqliteDatabase, session: str, method: str, path: str, body: Any = None):
    return await handle(call(method, path, session=session, body=body), make_services(db))


@pytest.fixture
async def admin(db: SqliteDatabase) -> str:
    return await signed_in(db, "admin")


async def test_zones_show_status_and_open_report_counts(db: SqliteDatabase, admin: str) -> None:
    zones = (await admin_call(db, admin, "GET", "/api/admin/zones")).body["zones"]
    assert len(zones) == 6
    assert sum(zone["open"] for zone in zones) == 58  # open reports in the example data
    assert all("polygon" not in zone for zone in zones)


async def test_pausing_a_zone_shows_on_the_public_map_and_on_new_reports(db: SqliteDatabase, admin: str) -> None:
    response = await admin_call(db, admin, "POST", "/api/admin/zones/Z-01", PAUSE)
    assert response.status == 200
    public = (await handle(ApiRequest("GET", "/api/zones"), make_services(db))).body["zones"]
    fort = next(zone for zone in public if zone["id"] == "Z-01")
    assert (fort["status"], fort["pause_reason"], fort["paused_until"]) == ("paused", PAUSE["pause_reason"], "2026-11-02")
    created = await new_report(db)  # in Fort, Z-01
    assert created["zone"]["status"] == "paused"


async def test_resuming_a_zone_clears_the_reason_and_date(db: SqliteDatabase, admin: str) -> None:
    response = await admin_call(db, admin, "POST", "/api/admin/zones/Z-03", {"status": "active"})
    assert response.body["zone"] == {"id": "Z-03", "status": "active", "pause_reason": None, "paused_until": None}


@pytest.mark.parametrize("change", [
    {"status": "paused", "paused_until": "2026-11-02"},
    {"status": "paused", "pause_reason": "Crew moved", "paused_until": "2026-10-01"},
    {"status": "paused", "pause_reason": "Crew moved", "paused_until": "soon"},
    {"status": "closed"},
])
async def test_a_pause_needs_a_reason_and_a_future_date(db: SqliteDatabase, admin: str, change: dict) -> None:
    assert (await admin_call(db, admin, "POST", "/api/admin/zones/Z-01", change)).status == 400


async def test_a_zone_change_is_in_the_audit_log(db: SqliteDatabase, admin: str) -> None:
    await admin_call(db, admin, "POST", "/api/admin/zones/Z-01", PAUSE)
    entry = (await admin_call(db, admin, "GET", "/api/admin/audit")).body["entries"][0]
    assert (entry["actor"], entry["action"], entry["target_id"]) == ("admin@example.test", "zone_changed", "Z-01")
    assert json.loads(entry["old_value"])["status"] == "active"


async def test_a_lower_priority_threshold_sends_more_reports_to_a_person(db: SqliteDatabase, admin: str) -> None:
    settings = (await admin_call(db, admin, "GET", "/api/admin/settings")).body
    rules = {**settings["rules"], "approval_priority_at_or_above": 3}
    assert (await admin_call(db, admin, "POST", "/api/admin/settings", {"rules": rules})).status == 200
    assert (await new_report(db, priority=3))["status"] == "needs_review"


async def test_switching_the_model_off_makes_the_rules_triage(db: SqliteDatabase, admin: str) -> None:
    settings = (await admin_call(db, admin, "GET", "/api/admin/settings")).body
    triage = {**settings["triage"], "model_enabled": False}
    await admin_call(db, admin, "POST", "/api/admin/settings", {"triage": triage})
    request = call("POST", "/api/triage", body={"id": "t-1", "text": "Huge pothole on Galle Road", "lat": 6.9,
                                                "lng": 79.85, "reported_at": "2026-10-25T08:00+05:30",
                                                "photo_url": None})
    response = await handle(request, make_services(db))  # FakeAi with no steps: any model call would fail the test
    assert response.body["triaged_by"] == "rules"


async def test_renamed_counters_and_types_reach_the_public_config(db: SqliteDatabase, admin: str) -> None:
    metrics = {"open": "still open", "fixed_30d": "fixed this month", "fixed_total": "fixed ever"}
    types = [{"key": "pothole", "label": "Road damage"}, {"key": "not_relevant", "label": "Not for us"}]
    await admin_call(db, admin, "POST", "/api/admin/settings", {"metrics": metrics, "report_types": types})
    config = (await handle(ApiRequest("GET", "/api/config"), make_services(db))).body
    assert config["metrics"] == metrics
    assert config["report_types"] == types


async def test_settings_that_do_not_hang_together_are_refused(db: SqliteDatabase, admin: str) -> None:
    only_potholes = [{"key": "pothole", "label": "Pothole"}]  # but rules still reject not_relevant
    response = await admin_call(db, admin, "POST", "/api/admin/settings", {"report_types": only_potholes})
    assert response.status == 400
    assert "not_relevant" in response.body["details"][0]


async def test_a_setting_change_is_in_the_audit_log(db: SqliteDatabase, admin: str) -> None:
    await admin_call(db, admin, "POST", "/api/admin/settings", {"city": "Kandy"})
    entry = (await admin_call(db, admin, "GET", "/api/admin/audit")).body["entries"][0]
    assert (entry["action"], entry["target_id"], entry["old_value"], entry["new_value"]) == (
        "setting_changed", "city", '"Colombo"', '"Kandy"')


async def sign_in(db: SqliteDatabase, email: str, password: str):
    return await handle(call("POST", "/api/auth/signin", body={"email": email, "password": password}),
                        make_services(db))


async def test_an_admin_adds_a_staff_member_who_can_then_sign_in(db: SqliteDatabase, admin: str) -> None:
    body = {"email": "New.Person@example.test", "password": "a long new password", "role": "staff"}
    response = await admin_call(db, admin, "POST", "/api/admin/users", body)
    assert response.status == 201
    assert response.body["user"]["email"] == "new.person@example.test"
    assert (await sign_in(db, "new.person@example.test", "a long new password")).status == 200
    assert (await admin_call(db, admin, "POST", "/api/admin/users", body)).status == 409  # same email again


@pytest.mark.parametrize("body", [
    {"email": "not-an-email", "password": "a long new password", "role": "staff"},
    {"email": "short@example.test", "password": "short", "role": "staff"},
    {"email": "boss@example.test", "password": "a long new password", "role": "owner"},
])
async def test_a_new_account_needs_a_valid_email_password_and_role(db: SqliteDatabase, admin: str,
                                                                   body: dict) -> None:
    assert (await admin_call(db, admin, "POST", "/api/admin/users", body)).status == 400


async def test_removing_a_staff_member_ends_their_session(db: SqliteDatabase, admin: str) -> None:
    staff = await signed_in(db, "staff")
    staff_id = (await db.first("SELECT id FROM users WHERE role = 'staff'"))["id"]
    response = await admin_call(db, admin, "POST", f"/api/admin/users/{staff_id}", {"active": False})
    assert response.body["user"]["active"] is False
    assert (await admin_call(db, staff, "GET", "/api/staff/queue")).status == 401
    assert (await sign_in(db, "staff@example.test", TEST_PASSWORD)).status == 401


async def test_an_admin_cannot_remove_or_demote_themselves(db: SqliteDatabase, admin: str) -> None:
    for change in ({"active": False}, {"role": "staff"}):
        assert (await admin_call(db, admin, "POST", "/api/admin/users/1", change)).status == 409


async def test_a_new_password_is_never_written_to_the_audit_log(db: SqliteDatabase, admin: str) -> None:
    await signed_in(db, "staff")
    await admin_call(db, admin, "POST", "/api/admin/users/2", {"password": "another long password"})
    entry = (await admin_call(db, admin, "GET", "/api/admin/audit")).body["entries"][0]
    assert "another long password" not in json.dumps(entry)
    assert json.loads(entry["new_value"])["password"] == "changed"
    new_session = session_from(await sign_in(db, "staff@example.test", "another long password"))
    assert new_session
