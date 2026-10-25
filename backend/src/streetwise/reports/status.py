"""Report statuses, what the public may see, and who decided."""

from typing import Any

from streetwise.triage.types import Route

STATUS_FOR_ROUTE: dict[Route, str] = {
    "publish": "published",
    "needs_approval": "needs_review",
    "reject": "rejected",
}

# Statuses that may appear on the public map. needs_review and rejected never do.
PUBLIC_STATUSES = ("published", "in_progress", "fixed")
FIXED_SHOWN_FOR_DAYS = 30


def status_for_route(route: Route) -> str:
    return STATUS_FOR_ROUTE[route]


def decided_by(report: dict[str, Any]) -> str:
    """Who made the last decision: person (staff reviewed it), model, rules, or example (seed data)."""
    if report.get("reviewed_by") is not None:
        return "person"
    if report.get("triaged_by"):
        return report["triaged_by"]
    return "example" if report.get("is_example") else "rules"
