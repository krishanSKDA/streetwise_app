from streetwise.db.settings import load_settings
from streetwise.db.zones import list_zones
from streetwise.log import log
from streetwise.rate_limit import enforce_rate_limit
from streetwise.services import Services
from streetwise.triage.triage import TriageContext, triage_report
from streetwise.triage.validate_request import validate_triage_request
from streetwise.web import ApiError, ApiRequest, ApiResponse, client_address, ok, read_json

MAX_BODY_BYTES = 16 * 1024
# Generous so the marker's batch of hidden reports is not refused, but still a limit.
TRIAGE_CALLS_PER_MINUTE = 200


async def triage(request: ApiRequest, services: Services) -> ApiResponse:
    """The contract endpoint: open to the marker, rate limited, never stores a report."""
    await enforce_rate_limit(services.db, "triage", client_address(request), TRIAGE_CALLS_PER_MINUTE, services.now())
    body = read_json(request, MAX_BODY_BYTES)

    triage_request, errors = validate_triage_request(body)
    if triage_request is None:
        raise ApiError(400, "invalid_request", "The request does not match the contract", errors)

    settings = await load_settings(services.db)
    zones = await list_zones(services.db)
    result = await triage_report(triage_request, TriageContext(ai=services.ai, settings=settings, zones=zones))
    log("triage_done", id=result["id"], route=result["route"], triaged_by=result["triaged_by"])
    return ok(result)
