import json
from typing import Any

from streetwise.db import reports as store
from streetwise.db.settings import load_settings
from streetwise.db.zones import list_zones
from streetwise.log import log
from streetwise.rate_limit import enforce_rate_limit
from streetwise.reports.photos import MAX_PHOTO_BYTES
from streetwise.reports.status import PUBLIC_STATUSES, decided_by, status_for_route
from streetwise.reports.timeline import build_timeline
from streetwise.reports.tokens import follow_path, hash_token, new_follow_token, new_report_id, token_matches
from streetwise.reports.validate import NewReport, validate_new_report
from streetwise.services import Services
from streetwise.settings import Settings
from streetwise.staff.access import current_user
from streetwise.timestamps import iso_utc
from streetwise.triage.triage import TriageContext, triage_report
from streetwise.triage.types import TriageResult
from streetwise.web import ApiError, ApiRequest, ApiResponse, client_address, ok, read_json

REPORTS_PER_MINUTE = 5
# A 5 MB photo is about 6.7 MB as base64, plus the text and the JSON around it.
MAX_REPORT_BODY_BYTES = MAX_PHOTO_BYTES * 4 // 3 + 64 * 1024


def _link_not_found() -> ApiError:
    return ApiError(404, "not_found", "No report matches this link")


def _zone_summary(zone: dict[str, Any]) -> dict[str, Any]:
    return {key: zone[key] for key in ("id", "name", "status", "pause_reason", "paused_until")}


def _type_labels(settings: Settings) -> dict[str, str]:
    return {t["key"]: t["label"] for t in settings["report_types"]}


async def _triage(new: NewReport, report_id: str, services: Services, settings: Settings,
                  zones: list[dict[str, Any]]) -> TriageResult:
    request = {"id": report_id, "text": new.text, "lat": new.lat, "lng": new.lng,
               "reported_at": iso_utc(services.now()), "photo_url": None}
    return await triage_report(request, TriageContext(ai=services.ai, settings=settings, zones=zones))


async def _record_events(services: Services, report_id: str, result: TriageResult, status: str) -> None:
    now = services.now()
    triage = json.dumps({"type": result["type"], "priority": result["priority"], "triaged_by": result["triaged_by"]})
    await store.add_event(services.db, report_id, "citizen", "received", now)
    await store.add_event(services.db, report_id, "system", "triaged", now, field="triage", new_value=triage)
    await store.add_event(services.db, report_id, "system", "status", now, field="status",
                          old_value="received", new_value=status, note=f"route: {result['route']}")


async def create_report(request: ApiRequest, services: Services) -> ApiResponse:
    """A citizen's report: checked, triaged, stored with its events. Returns the private follow link."""
    await enforce_rate_limit(services.db, "report", client_address(request), REPORTS_PER_MINUTE, services.now())
    settings = await load_settings(services.db)
    new, errors = validate_new_report(read_json(request, MAX_REPORT_BODY_BYTES), settings["map"]["bounds"])
    if new is None:
        raise ApiError(400, "invalid_report", "Please check the form", errors)

    zones = await list_zones(services.db)
    report_id, token = new_report_id(), new_follow_token()
    result = await _triage(new, report_id, services, settings, zones)
    status = status_for_route(result["route"])
    created_at = iso_utc(services.now())

    await store.insert_report(services.db, {
        "id": report_id, "text": new.text, "lat": new.lat, "lng": new.lng,
        "type": result["type"], "size": result["size"], "priority": result["priority"], "zone_id": result["zone"],
        "confidence": result["confidence"], "reason": result["reason"], "route": result["route"],
        "triaged_by": result["triaged_by"], "status": status, "follow_token_hash": hash_token(token),
        "photo_mime": new.photo.mime if new.photo else None, "created_at": created_at, "updated_at": created_at,
    })
    if new.photo:
        await store.save_photo(services.db, report_id, new.photo.base64)
    await _record_events(services, report_id, result, status)
    log("report_created", id=report_id, route=result["route"], triaged_by=result["triaged_by"],
        has_photo=new.photo is not None)

    zone = next(z for z in zones if z["id"] == result["zone"])
    return ok({"id": report_id, "follow_url": follow_path(report_id, token), "status": status,
               "zone": _zone_summary(zone), "received_at": created_at}, status=201)


def _public_view(row: dict[str, Any]) -> dict[str, Any]:
    view = {key: row[key] for key in ("id", "text", "lat", "lng", "type", "size", "priority", "zone", "status",
                                      "created_at", "fixed_at", "voices")}
    return {**view, "has_photo": bool(row["has_photo"]), "is_example": bool(row["is_example"]),
            "decided_by": decided_by(row)}


async def _check_filters(services: Services, query: dict[str, str]) -> dict[str, str | None]:
    filters = {"type": query.get("type") or None, "zone": query.get("zone") or None,
               "status": query.get("status") or None}
    settings = await load_settings(services.db)
    problems = []
    if filters["type"] and filters["type"] not in _type_labels(settings):
        problems.append("type is not a known report type")
    if filters["zone"] and filters["zone"] not in {z["id"] for z in await list_zones(services.db)}:
        problems.append("zone is not a known zone")
    if filters["status"] and filters["status"] not in PUBLIC_STATUSES:
        problems.append(f"status must be one of {', '.join(PUBLIC_STATUSES)}")
    if problems:
        raise ApiError(400, "invalid_filter", "The filters are not valid", problems)
    return filters


async def list_reports(request: ApiRequest, services: Services) -> ApiResponse:
    """Public reports only: open, and fixed in the last 30 days."""
    filters = await _check_filters(services, request.query)
    rows = await store.list_public_reports(services.db, services.now(), **filters)
    return ok({"reports": [_public_view(row) for row in rows]})


async def follow_report(request: ApiRequest, services: Services) -> ApiResponse:
    """The private status page data. A wrong token and an unknown id get the same 404."""
    report = await store.get_report(services.db, request.params["report_id"])
    if report is None or not token_matches(request.query.get("token"), report["follow_token_hash"]):
        raise _link_not_found()

    settings = await load_settings(services.db)
    zones = {z["id"]: z for z in await list_zones(services.db)}
    merged_into = None
    if report["merged_into"]:
        main = await store.get_report(services.db, report["merged_into"])
        merged_into = {"id": main["id"], "status": main["status"]} if main else None

    return ok({
        "id": report["id"], "text": report["text"], "status": report["status"],
        "type": report["type"], "priority": report["priority"], "created_at": report["created_at"],
        "zone": _zone_summary(zones[report["zone_id"]]) if report["zone_id"] in zones else None,
        "has_photo": report["photo_mime"] is not None, "merged_into": merged_into,
        "timeline": build_timeline(await store.list_events(services.db, report["id"]), _type_labels(settings)),
    })


async def _may_see_photo(request: ApiRequest, services: Services, report: dict[str, Any]) -> bool:
    if report["status"] in PUBLIC_STATUSES:
        return True
    if token_matches(request.query.get("token"), report["follow_token_hash"]):
        return True
    return await current_user(request, services) is not None  # any signed-in staff member


async def report_photo(request: ApiRequest, services: Services) -> ApiResponse:
    """The photo of a public report; of any report with its follow token or for staff."""
    report = await store.get_report(services.db, request.params["report_id"])
    if report is None or report["photo_mime"] is None or not await _may_see_photo(request, services, report):
        raise ApiError(404, "not_found", "This report has no photo")
    data = await store.load_photo(services.db, report["id"])
    return ok({"photo": f"data:{report['photo_mime']};base64,{data}"})
