"""Staff routes: the queue, everything about one report, and the review actions.
Every route starts with require_role, so the role is checked on the server for every call."""

from datetime import datetime, timedelta
from typing import Any

from streetwise.database import Row
from streetwise.db import reports as store
from streetwise.db import review as review_store
from streetwise.db.settings import load_settings
from streetwise.db.zones import list_zones
from streetwise.log import log
from streetwise.reports.status import decided_by
from streetwise.services import Services
from streetwise.staff.access import require_role
from streetwise.staff.checks import check_edits, check_reason
from streetwise.staff.duplicates import likely_duplicates
from streetwise.staff.queue import build_queue, queue_reasons
from streetwise.staff.review import EDITABLE_STATUSES, MERGE_TARGET_STATUSES, REVIEW_ACTIONS, next_status
from streetwise.timestamps import iso_utc
from streetwise.web import ApiError, ApiRequest, ApiResponse, ok, read_json_object

MAX_ACTION_BODY_BYTES = 8 * 1024
# How far back a published report can still join the queue as a possible duplicate.
DUPLICATE_WINDOW = timedelta(days=14)


def _body(request: ApiRequest) -> dict[str, Any]:
    return read_json_object(request, MAX_ACTION_BODY_BYTES)


async def _find_report(services: Services, report_id: str) -> Row:
    report = await store.get_report(services.db, report_id)
    if report is None:
        raise ApiError(404, "not_found", "No report with this id")
    return report


def _with_flags(row: Row) -> dict[str, Any]:
    return {**row, "has_photo": bool(row["has_photo"]), "is_example": bool(row["is_example"])}


async def queue(request: ApiRequest, services: Services) -> ApiResponse:
    """Reports that need a person, most urgent first, with counts per reason."""
    await require_role(request, services, "staff")
    settings = await load_settings(services.db)
    candidates = await review_store.list_queue_candidates(services.db, iso_utc(services.now() - DUPLICATE_WINDOW))
    items, counts = build_queue(candidates, await review_store.list_open_reports(services.db), settings["rules"])
    return ok({"items": [_with_flags(item) for item in items], "counts": counts})


async def report_detail(request: ApiRequest, services: Services) -> ApiResponse:
    """Everything about one report: the AI decision and reason, likely duplicates, history."""
    await require_role(request, services, "staff")
    report = await _find_report(services, request.params["report_id"])
    settings = await load_settings(services.db)
    zone = next((z for z in await list_zones(services.db) if z["id"] == report["zone_id"]), None)
    duplicates = [] if report["status"] == "merged" else likely_duplicates(
        report, await review_store.list_open_reports(services.db))
    view = {key: value for key, value in report.items() if key != "follow_token_hash"}

    return ok({
        "report": {**view, "has_photo": report["photo_mime"] is not None, "is_example": bool(report["is_example"]),
                   "decided_by": decided_by(report)},
        "zone": {key: value for key, value in zone.items() if key != "polygon"} if zone else None,
        "reasons": queue_reasons(report, settings["rules"], bool(duplicates)),
        "duplicates": duplicates,
        "merged_reports": await store.list_merged_ids(services.db, report["id"]),
        "events": await store.list_events_with_actors(services.db, report["id"]),
    })


def _as_text(value: Any) -> str | None:
    return None if value is None else str(value)


async def _record_events(services: Services, user: Row, report: Row, action: str, edits: dict[str, Any],
                         new_status: str, note: str | None, moment: datetime) -> None:
    actor = {"actor_id": user["id"]}
    for field, value in edits.items():
        await store.add_event(services.db, report["id"], "person", "edited", moment, **actor, field=field,
                              old_value=_as_text(report[field]), new_value=_as_text(value))
    if new_status != report["status"]:
        await store.add_event(services.db, report["id"], "person", "status", moment, **actor, field="status",
                              old_value=report["status"], new_value=new_status, note=note)
    elif action == "approve":
        await store.add_event(services.db, report["id"], "person", "reviewed", moment, **actor,
                              note="Checked and kept as it is")


async def _change(services: Services, user: Row, report: Row, action: str, *, edits: dict[str, Any] | None = None,
                  note: str | None = None, merged_into: str | None = None) -> str:
    """One staff action: update the report, unless someone changed it meanwhile, and log it."""
    new_status = report["status"] if action == "edit" else next_status(action, report["status"])
    moment = services.now()
    changes: dict[str, Any] = {**(edits or {}), "status": new_status, "updated_at": iso_utc(moment)}
    if action in REVIEW_ACTIONS:
        changes |= {"reviewed_by": user["id"], "reviewed_at": iso_utc(moment)}
    if new_status == "fixed":
        changes["fixed_at"] = iso_utc(moment)
    if merged_into:
        changes["merged_into"] = merged_into

    if not await store.update_report(services.db, report["id"], report["status"], changes):
        raise ApiError(409, "changed_meanwhile", "Someone else changed this report just now. Reload it.")
    await _record_events(services, user, report, action, edits or {}, new_status, note, moment)
    log("staff_action", action=action, report=report["id"], user_id=user["id"])
    return new_status


async def _edits_from(request: ApiRequest, services: Services, report: Row) -> dict[str, Any]:
    edits = check_edits(_body(request), await load_settings(services.db))
    return {field: value for field, value in edits.items() if report[field] != value}


async def approve(request: ApiRequest, services: Services) -> ApiResponse:
    """Publish as it is, or with the type, size or priority changed first."""
    user = await require_role(request, services, "staff")
    report = await _find_report(services, request.params["report_id"])
    status = await _change(services, user, report, "approve", edits=await _edits_from(request, services, report))
    return ok({"id": report["id"], "status": status})


async def edit(request: ApiRequest, services: Services) -> ApiResponse:
    user = await require_role(request, services, "staff")
    report = await _find_report(services, request.params["report_id"])
    if report["status"] not in EDITABLE_STATUSES:
        raise ApiError(409, "not_allowed_now", f"A report that is {report['status']} cannot be edited")
    edits = await _edits_from(request, services, report)
    if not edits:
        raise ApiError(400, "invalid_edit", "Nothing to change")
    return ok({"id": report["id"], "status": await _change(services, user, report, "edit", edits=edits)})


async def reject(request: ApiRequest, services: Services) -> ApiResponse:
    user = await require_role(request, services, "staff")
    report = await _find_report(services, request.params["report_id"])
    reason = check_reason(_body(request))
    return ok({"id": report["id"], "status": await _change(services, user, report, "reject", note=reason)})


async def _merge_target(services: Services, report: Row, into: Any) -> Row:
    target_id = into.strip() if isinstance(into, str) else ""
    if not target_id:
        raise ApiError(400, "invalid_merge", "Choose the report to merge into")
    if target_id == report["id"]:
        raise ApiError(400, "invalid_merge", "A report cannot be merged into itself")
    target = await store.get_report(services.db, target_id)
    if target is None:
        raise ApiError(400, "invalid_merge", f"No report with the id {target_id}")
    if target["status"] not in MERGE_TARGET_STATUSES:
        raise ApiError(409, "invalid_merge", "Merge into an open report: waiting, published or in progress")
    return target


async def merge(request: ApiRequest, services: Services) -> ApiResponse:
    """The report becomes one more voice on the main report; its follow link points there."""
    user = await require_role(request, services, "staff")
    report = await _find_report(services, request.params["report_id"])
    target = await _merge_target(services, report, _body(request).get("into"))
    status = await _change(services, user, report, "merge", merged_into=target["id"],
                           note=f"Merged into {target['id']}")
    await store.move_merged_reports(services.db, report["id"], target["id"])
    return ok({"id": report["id"], "status": status, "merged_into": target["id"]})


async def _progress(request: ApiRequest, services: Services, action: str) -> ApiResponse:
    user = await require_role(request, services, "staff")
    report = await _find_report(services, request.params["report_id"])
    return ok({"id": report["id"], "status": await _change(services, user, report, action)})


async def mark_in_progress(request: ApiRequest, services: Services) -> ApiResponse:
    return await _progress(request, services, "in_progress")


async def mark_fixed(request: ApiRequest, services: Services) -> ApiResponse:
    return await _progress(request, services, "fixed")
