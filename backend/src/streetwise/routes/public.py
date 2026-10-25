from streetwise.db.stats import get_city_stats
from streetwise.db.zones import list_zones
from streetwise.services import Services
from streetwise.web import ApiRequest, ApiResponse, ok


async def health(_: ApiRequest, __: Services) -> ApiResponse:
    return ok({"ok": True})


async def zones(_: ApiRequest, services: Services) -> ApiResponse:
    return ok({"zones": await list_zones(services.db)})


async def stats(_: ApiRequest, services: Services) -> ApiResponse:
    return ok(await get_city_stats(services.db, services.now()))
