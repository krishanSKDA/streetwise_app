"""The staff queue: which reports need a person, and why."""

from typing import Any

from streetwise.settings import RoutingRules
from streetwise.staff.duplicates import likely_duplicates

REASONS = ("high_priority", "low_confidence", "not_relevant", "possible_duplicate")


def queue_reasons(report: dict[str, Any], rules: RoutingRules, has_duplicate: bool) -> list[str]:
    """Why a report is in the queue, with today's thresholds from settings."""
    reasons = []
    if report["priority"] is not None and report["priority"] >= rules["approval_priority_at_or_above"]:
        reasons.append("high_priority")
    if report["confidence"] is not None and report["confidence"] < rules["approval_confidence_below"]:
        reasons.append("low_confidence")
    if report["type"] in rules["reject_types"]:
        reasons.append("not_relevant")
    if has_duplicate:
        reasons.append("possible_duplicate")
    return reasons


def build_queue(candidates: list[dict[str, Any]], open_reports: list[dict[str, Any]],
                rules: RoutingRules) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """candidates come sorted by priority, then age. A published report stays public but
    joins the queue when an older open report looks like the same problem."""
    items = []
    for report in candidates:
        older = [other for other in open_reports if other["created_at"] < report["created_at"]]
        duplicates = likely_duplicates(report, older)
        if report["status"] == "published" and not duplicates:
            continue
        items.append({**report, "reasons": queue_reasons(report, rules, bool(duplicates)),
                      "duplicate_of": [d["id"] for d in duplicates]})
    counts = {reason: sum(reason in item["reasons"] for item in items) for reason in REASONS}
    return items, counts
