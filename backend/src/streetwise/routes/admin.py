"""Admin routes: zones, settings, staff accounts and the audit log. Admin role only.
Every change is written to admin_events, so the audit log shows who changed what."""

import json
from typing import Any

from streetwise.database import Row
from streetwise.db import users as users_store
from streetwise.db import zones as zones_store
from streetwise.db.audit import add_admin_event, list_audit
from streetwise.db.settings import load_settings, save_setting
from streetwise.log import log
from streetwise.services import Services
from streetwise.staff.access import require_role
from streetwise.staff.checks import check_new_user, check_user_change, check_zone_change
from streetwise.staff.passwords import hash_password
from streetwise.staff.settings_check import check_settings_change
from streetwise.web import ApiError, ApiRequest, ApiResponse, ok, read_json_object

MAX_ADMIN_BODY_BYTES = 32 * 1024
ZONE_FIELDS = ("status", "pause_reason", "paused_until")


async def zones_overview(request: ApiRequest, services: Services) -> ApiResponse:
    """The zones with status, pause reason and date, and how many reports are open in each."""
    await require_role(request, services, "admin")
    counts = await zones_store.count_reports_by_zone(services.db)
    zones = [{**{key: value for key, value in zone.items() if key != "polygon"},
              **counts.get(zone["id"], {"open": 0, "needs_review": 0})}
             for zone in await zones_store.list_zones(services.db)]
    return ok({"zones": zones})


async def update_zone(request: ApiRequest, services: Services) -> ApiResponse:
    """Pause a zone with a reason and a date, or make it active again."""
    user = await require_role(request, services, "admin")
    zone = await zones_store.get_zone(services.db, request.params["zone_id"])
    if zone is None:
        raise ApiError(404, "not_found", "No zone with this id")
    now = services.now()
    change = check_zone_change(read_json_object(request, MAX_ADMIN_BODY_BYTES), now.date())

    await zones_store.update_zone(services.db, zone["id"], change, now)
    old = {field: zone[field] for field in ZONE_FIELDS}
    await add_admin_event(services.db, user["id"], "zone_changed", "zone", zone["id"], json.dumps(old),
                          json.dumps(change), now)
    log("zone_changed", zone=zone["id"], status=change["status"], user_id=user["id"])
    return ok({"zone": {"id": zone["id"], **change}})


async def get_settings(request: ApiRequest, services: Services) -> ApiResponse:
    await require_role(request, services, "admin")
    return ok(await load_settings(services.db))


async def update_settings(request: ApiRequest, services: Services) -> ApiResponse:
    """Saves whole top-level keys (for example "rules"). Takes effect on the next request."""
    user = await require_role(request, services, "admin")
    current = await load_settings(services.db)
    changes, problems = check_settings_change(read_json_object(request, MAX_ADMIN_BODY_BYTES), current)
    if problems:
        raise ApiError(400, "invalid_settings", "Please check the settings", problems)

    now = services.now()
    for key, value in changes.items():
        await save_setting(services.db, key, value, user["id"], now)
        await add_admin_event(services.db, user["id"], "setting_changed", "settings", key,
                              json.dumps(current[key]), json.dumps(value), now)
    log("settings_changed", keys=sorted(changes), user_id=user["id"])
    return ok(await load_settings(services.db))


def _user_view(user: Row) -> dict[str, Any]:
    return {"id": user["id"], "email": user["email"], "role": user["role"], "active": bool(user["active"]),
            "created_at": user["created_at"]}


async def list_users(request: ApiRequest, services: Services) -> ApiResponse:
    await require_role(request, services, "admin")
    return ok({"users": [_user_view(user) for user in await users_store.list_users(services.db)]})


async def create_user(request: ApiRequest, services: Services) -> ApiResponse:
    admin = await require_role(request, services, "admin")
    email, password, role = check_new_user(read_json_object(request, MAX_ADMIN_BODY_BYTES))
    if await users_store.find_user_by_email(services.db, email):
        raise ApiError(409, "email_taken", "There is already an account with this email")

    now = services.now()
    user = await users_store.insert_user(services.db, email, await hash_password(password, services.pbkdf2), role, now)
    await add_admin_event(services.db, admin["id"], "user_added", "user", str(user["id"]), None,
                          json.dumps({"email": email, "role": role}), now)
    log("user_added", user_id=user["id"], role=role, by=admin["id"])
    return ok({"user": _user_view(user)}, status=201)


def _user_id(value: str) -> int | None:
    return int(value) if value.isascii() and value.isdigit() and len(value) <= 9 else None


async def update_user(request: ApiRequest, services: Services) -> ApiResponse:
    """Change a role, remove or restore access, or set a new password. Removing access
    (active false) keeps the account, so the audit log still names who did what."""
    admin = await require_role(request, services, "admin")
    user_id = _user_id(request.params["user_id"])
    target = await users_store.get_user(services.db, user_id) if user_id is not None else None
    if target is None:
        raise ApiError(404, "not_found", "No account with this id")
    changes = check_user_change(read_json_object(request, MAX_ADMIN_BODY_BYTES))
    if target["id"] == admin["id"] and ("role" in changes or changes.get("active") == 0):
        raise ApiError(409, "own_account", "You cannot change your own role or remove your own access")

    stored = {key: value for key, value in changes.items() if key != "password"}
    if "password" in changes:
        stored["password_hash"] = await hash_password(changes["password"], services.pbkdf2)
    await users_store.update_user(services.db, target["id"], stored)
    if changes.get("active") == 0 or "password" in changes:
        await users_store.delete_user_sessions(services.db, target["id"])  # signs them out everywhere

    old = {"role": target["role"], "active": bool(target["active"])}
    new = {"role": changes.get("role", target["role"]), "active": bool(changes.get("active", target["active"]))}
    if "password" in changes:
        new["password"] = "changed"  # never the password itself
    await add_admin_event(services.db, admin["id"], "user_changed", "user", str(target["id"]), json.dumps(old),
                          json.dumps(new), services.now())
    log("user_changed", user_id=target["id"], fields=sorted(changes), by=admin["id"])
    return ok({"user": _user_view(await users_store.get_user(services.db, target["id"]))})


async def audit(request: ApiRequest, services: Services) -> ApiResponse:
    """Who did what to which report or setting, newest first.
    ?actor=<user id> or ?actor=system, and ?report=<report id>."""
    await require_role(request, services, "admin")
    actor = request.query.get("actor") or None
    report_id = request.query.get("report") or None
    actor_id = _user_id(actor) if actor and actor != "system" else None
    if actor and actor != "system" and actor_id is None:
        raise ApiError(400, "invalid_filter", "actor must be a user id or system")
    if report_id and len(report_id) > 40:
        raise ApiError(400, "invalid_filter", "report must be a report id")
    entries = await list_audit(services.db, actor_id=actor_id, system_only=actor == "system",
                               report_id=report_id.strip() if report_id else None)
    return ok({"entries": entries})
