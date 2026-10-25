from streetwise.db.settings import load_settings
from streetwise.db.stats import get_city_stats
from streetwise.db.zones import list_zones
from streetwise.services import Services
from streetwise.web import ApiRequest, ApiResponse, ok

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
