from streetwise.db.settings import load_settings
from streetwise.db.stats import get_city_stats, get_daily_series
from streetwise.db.zones import list_zones
from streetwise.services import Services
from streetwise.web import ApiError, ApiRequest, ApiResponse, ok

# The settings the public pages need. Routing rules and model settings stay private.
PUBLIC_SETTINGS = ("city", "map", "report_types", "sizes", "metrics")


async def health(_: ApiRequest, __: Services) -> ApiResponse:
    return ok({"ok": True})


async def config(_: ApiRequest, services: Services) -> ApiResponse:
    settings = await load_settings(services.db)
    return ok({key: settings[key] for key in PUBLIC_SETTINGS})


async def zones(_: ApiRequest, services: Services) -> ApiResponse:
    return ok({"zones": await list_zones(services.db)})


async def stats(_: ApiRequest, services: Services) -> ApiResponse:
    return ok(await get_city_stats(services.db, services.now()))


async def daily_stats(request: ApiRequest, services: Services) -> ApiResponse:
    """The 30 day chart: reports and fixes per day, for the city or one zone (?zone=Z-01)."""
    zone = request.query.get("zone") or None
    if zone and zone not in {z["id"] for z in await list_zones(services.db)}:
        raise ApiError(400, "invalid_filter", "zone is not a known zone")
    return ok({"zone": zone, "days": await get_daily_series(services.db, services.now(), zone)})
