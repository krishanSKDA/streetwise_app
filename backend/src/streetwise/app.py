"""The API: every route in one table, and one place that turns errors into JSON."""

from streetwise.log import log
from streetwise.router import Router
from streetwise.routes import admin, auth, public, reports, staff, summary, triage
from streetwise.services import Services
from streetwise.web import ApiError, ApiRequest, ApiResponse


def build_router() -> Router:
    router = Router()
    # Public
    router.add("GET", "/api/health", public.health)
    router.add("GET", "/api/config", public.config)
    router.add("GET", "/api/zones", public.zones)
    router.add("GET", "/api/stats", public.stats)
    router.add("GET", "/api/stats/daily", public.daily_stats)
    router.add("GET", "/api/stats/forecast", public.forecast)
    router.add("GET", "/api/summary/weekly", summary.weekly_summary)
    router.add("GET", "/api/reports", reports.list_reports)
    router.add("POST", "/api/reports", reports.create_report)
    router.add("GET", "/api/reports/{report_id}/follow", reports.follow_report)
    router.add("GET", "/api/reports/{report_id}/photo", reports.report_photo)
    router.add("POST", "/api/triage", triage.triage)
    # Sign in
    router.add("POST", "/api/auth/signin", auth.sign_in)
    router.add("POST", "/api/auth/signout", auth.sign_out)
    router.add("GET", "/api/auth/me", auth.me)
    # Staff (staff and admin)
    router.add("GET", "/api/staff/queue", staff.queue)
    router.add("GET", "/api/staff/reports/{report_id}", staff.report_detail)
    router.add("POST", "/api/staff/reports/{report_id}/approve", staff.approve)
    router.add("POST", "/api/staff/reports/{report_id}/edit", staff.edit)
    router.add("POST", "/api/staff/reports/{report_id}/reject", staff.reject)
    router.add("POST", "/api/staff/reports/{report_id}/merge", staff.merge)
    router.add("POST", "/api/staff/reports/{report_id}/in-progress", staff.mark_in_progress)
    router.add("POST", "/api/staff/reports/{report_id}/fixed", staff.mark_fixed)
    # Admin only
    router.add("GET", "/api/admin/zones", admin.zones_overview)
    router.add("POST", "/api/admin/zones/{zone_id}", admin.update_zone)
    router.add("GET", "/api/admin/settings", admin.get_settings)
    router.add("POST", "/api/admin/settings", admin.update_settings)
    router.add("GET", "/api/admin/users", admin.list_users)
    router.add("POST", "/api/admin/users", admin.create_user)
    router.add("POST", "/api/admin/users/{user_id}", admin.update_user)
    router.add("GET", "/api/admin/audit", admin.audit)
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
