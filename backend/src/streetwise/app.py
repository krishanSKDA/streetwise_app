"""The API: every route in one table, and one place that turns errors into JSON."""

from streetwise.log import log
from streetwise.router import Router
from streetwise.routes import public, triage
from streetwise.services import Services
from streetwise.web import ApiError, ApiRequest, ApiResponse


def build_router() -> Router:
    router = Router()
    router.add("GET", "/api/health", public.health)
    router.add("GET", "/api/zones", public.zones)
    router.add("GET", "/api/stats", public.stats)
    router.add("POST", "/api/triage", triage.triage)
    return router


ROUTER = build_router()


async def handle(request: ApiRequest, services: Services) -> ApiResponse:
    try:
        handler = ROUTER.resolve(request)
        return await handler(request, services)
    except ApiError as error:
        return error.to_response()
    except Exception as error:
        log("unhandled_error", path=request.path, error=type(error).__name__, detail=str(error)[:200])
        return ApiError(500, "internal_error", "Something went wrong on our side").to_response()
