from datetime import timedelta

from streetwise.db.settings import load_settings
from streetwise.db.stats import count_by_zone_and_day, get_city_stats, get_daily_series
from streetwise.db.zones import list_zones
from streetwise.forecast import WINDOW_DAYS, forecast_zone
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


async def forecast(_: ApiRequest, services: Services) -> ApiResponse:
    """Expected reports per zone for the next 7 days, with the error the method made last week."""
    yesterday = services.now().date() - timedelta(days=1)  # today is not over, so it is left out
    days = [(yesterday - timedelta(days=offset)).isoformat() for offset in range(WINDOW_DAYS - 1, -1, -1)]
    counts = await count_by_zone_and_day(services.db, days[0], days[-1])
    zones = [{"id": zone["id"], "name": zone["name"],
              **forecast_zone([counts.get((zone["id"], day), 0) for day in days])}
             for zone in await list_zones(services.db)]
    return ok({"from": days[0], "to": days[-1], "zones": zones})


async def daily_stats(request: ApiRequest, services: Services) -> ApiResponse:
    """The 30 day chart: reports and fixes per day, for the city or one zone (?zone=Z-01)."""
    zone = request.query.get("zone") or None
    if zone and zone not in {z["id"] for z in await list_zones(services.db)}:
        raise ApiError(400, "invalid_filter", "zone is not a known zone")
    return ok({"zone": zone, "days": await get_daily_series(services.db, services.now(), zone)})
