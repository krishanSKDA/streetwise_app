"""City settings: what an admin can change without a code change or a redeploy.

The defaults mirror streetwise.config.example.json (a test keeps them in step).
Stored settings live in the D1 `settings` table, one row per top-level key.
"""

import copy
from typing import Any, TypedDict


class ReportType(TypedDict):
    key: str
    label: str


class RoutingRules(TypedDict):
    approval_priority_at_or_above: int
    approval_confidence_below: float
    reject_types: list[str]


class TriageSettings(TypedDict):
    model_enabled: bool
    model: str
    model_timeout_ms: int
    model_retries: int


class Settings(TypedDict):
    city: str
    map: dict[str, Any]
    report_types: list[ReportType]
    sizes: list[str]
    metrics: dict[str, str]
    rules: RoutingRules
    triage: TriageSettings


DEFAULT_SETTINGS: Settings = {
    "city": "Colombo",
    "map": {"center": [79.878, 6.906], "zoom": 12.6, "bounds": [[79.84, 6.865], [79.916, 6.946]]},
    "report_types": [
        {"key": "pothole", "label": "Pothole"},
        {"key": "street_light", "label": "Street light"},
        {"key": "flooding", "label": "Flooding"},
        {"key": "rubbish", "label": "Rubbish"},
        {"key": "not_relevant", "label": "Not relevant"},
    ],
    "sizes": ["small", "medium", "large"],
    "metrics": {
        "open": "open reports",
        "fixed_30d": "fixed in the last 30 days",
        "fixed_total": "issues fixed, and counting",
    },
    "rules": {
        "approval_priority_at_or_above": 4,
        "approval_confidence_below": 0.7,
        "reject_types": ["not_relevant"],
    },
    "triage": {
        "model_enabled": True,
        "model": "@cf/google/gemma-4-26b-a4b-it",
        "model_timeout_ms": 4500,
        "model_retries": 1,
    },
}


def merge_settings(stored: dict[str, Any]) -> Settings:
    """Merge stored objects over the defaults, so a field added to the defaults later
    (like triage.model) still has a value on a database seeded before it existed."""
    merged: dict[str, Any] = copy.deepcopy(DEFAULT_SETTINGS)
    for key, value in stored.items():
        fallback = merged.get(key)
        if isinstance(fallback, dict) and isinstance(value, dict):
            merged[key] = {**fallback, **value}
        else:
            merged[key] = value
    return merged  # type: ignore[return-value]
