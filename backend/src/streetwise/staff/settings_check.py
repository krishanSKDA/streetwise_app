"""Checks an admin's settings change. Each key has its own check, and the result must
hang together: reject types must be report types, the map centre inside the map area."""

import math
import re
from typing import Any, Callable

from streetwise.settings import Settings

SLUG = re.compile(r"^[a-z][a-z0-9_]{0,29}$")
MODEL = re.compile(r"^@cf/[\w.\-/]{1,100}$")
METRIC_KEYS = ("open", "fixed_30d", "fixed_total")
RULE_KEYS = {"approval_priority_at_or_above", "approval_confidence_below", "reject_types"}
TRIAGE_KEYS = {"model_enabled", "model", "model_timeout_ms", "model_retries"}
MAX_MODEL_TIMEOUT_MS = 7000  # one attempt must fit in the 7.5 s triage budget


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _is_whole(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _text_problems(value: Any, name: str, max_length: int) -> list[str]:
    if not isinstance(value, str) or not value.strip() or len(value) > max_length:
        return [f"{name} must be 1 to {max_length} characters"]
    return []


def _slug_list_problems(values: list[Any], name: str) -> list[str]:
    problems = [f"{name} {i}: use lower case letters, digits and _ (like street_light)"
                for i, value in enumerate(values, start=1) if not isinstance(value, str) or not SLUG.match(value)]
    if len(set(map(str, values))) != len(values):
        problems.append(f"Each {name.lower()} must be different")
    return problems


def check_city(value: Any) -> list[str]:
    return _text_problems(value, "The city name", 60)


def check_report_types(value: Any) -> list[str]:
    if not isinstance(value, list) or not 1 <= len(value) <= 12:
        return ["Report types must be a list of 1 to 12 types"]
    if not all(isinstance(t, dict) and set(t) == {"key", "label"} for t in value):
        return ["Each report type needs a key and a label"]
    problems = _slug_list_problems([t["key"] for t in value], "Type key")
    for i, report_type in enumerate(value, start=1):
        problems += _text_problems(report_type["label"], f"Type {i} label", 40)
    return problems


def check_sizes(value: Any) -> list[str]:
    if not isinstance(value, list) or not 1 <= len(value) <= 6:
        return ["Sizes must be a list of 1 to 6 names"]
    return _slug_list_problems(value, "Size")


def check_metrics(value: Any) -> list[str]:
    if not isinstance(value, dict) or set(value) != set(METRIC_KEYS):
        return [f"Counter names need exactly: {', '.join(METRIC_KEYS)}"]
    return [problem for key in METRIC_KEYS for problem in _text_problems(value[key], f"Counter name {key}", 60)]


def check_rules(value: Any) -> list[str]:
    if not isinstance(value, dict) or set(value) != RULE_KEYS:
        return [f"Rules need exactly: {', '.join(sorted(RULE_KEYS))}"]
    problems = []
    priority, confidence = value["approval_priority_at_or_above"], value["approval_confidence_below"]
    if not _is_whole(priority) or not 1 <= priority <= 5:
        problems.append("The priority threshold must be a whole number from 1 to 5")
    if not _is_number(confidence) or not 0 <= confidence <= 1:
        problems.append("The confidence threshold must be a number from 0 to 1")
    if not isinstance(value["reject_types"], list) or not all(isinstance(t, str) for t in value["reject_types"]):
        problems.append("Reject types must be a list of type keys")
    return problems


def _point_problems(point: Any, name: str) -> list[str]:
    if not isinstance(point, list) or len(point) != 2 or not all(_is_number(n) for n in point):
        return [f"{name} must be [longitude, latitude]"]
    lng, lat = point
    if not -180 <= lng <= 180 or not -90 <= lat <= 90:
        return [f"{name} is not a place on Earth"]
    return []


def check_map(value: Any) -> list[str]:
    if not isinstance(value, dict) or set(value) != {"center", "zoom", "bounds"}:
        return ["The map needs center, zoom and bounds"]
    bounds = value["bounds"]
    if not isinstance(bounds, list) or len(bounds) != 2:
        return ["The map area must be [[west, south], [east, north]]"]
    problems = (_point_problems(value["center"], "The map centre") + _point_problems(bounds[0], "The south-west corner")
                + _point_problems(bounds[1], "The north-east corner"))
    if not _is_number(value["zoom"]) or not 1 <= value["zoom"] <= 20:
        problems.append("The zoom must be a number from 1 to 20")
    if problems:
        return problems
    (west, south), (east, north), (lng, lat) = bounds[0], bounds[1], value["center"]
    if not (west < east and south < north):
        return ["The south-west corner must be south and west of the north-east corner"]
    if not (west <= lng <= east and south <= lat <= north):
        return ["The map centre must be inside the map area"]
    return []


def check_triage(value: Any) -> list[str]:
    if not isinstance(value, dict) or set(value) != TRIAGE_KEYS:
        return [f"The AI settings need exactly: {', '.join(sorted(TRIAGE_KEYS))}"]
    problems = []
    if not isinstance(value["model_enabled"], bool):
        problems.append("model_enabled must be true or false")
    if not isinstance(value["model"], str) or not MODEL.match(value["model"]):
        problems.append("The model must be a Workers AI model name like @cf/google/gemma-4-26b-a4b-it")
    if not _is_whole(value["model_timeout_ms"]) or not 500 <= value["model_timeout_ms"] <= MAX_MODEL_TIMEOUT_MS:
        problems.append(f"The model timeout must be 500 to {MAX_MODEL_TIMEOUT_MS} ms")
    if not _is_whole(value["model_retries"]) or not 0 <= value["model_retries"] <= 2:
        problems.append("Model retries must be 0, 1 or 2")
    return problems


CHECKS: dict[str, Callable[[Any], list[str]]] = {
    "city": check_city,
    "map": check_map,
    "report_types": check_report_types,
    "sizes": check_sizes,
    "metrics": check_metrics,
    "rules": check_rules,
    "triage": check_triage,
}


def _check_together(settings: dict[str, Any]) -> list[str]:
    type_keys = {t["key"] for t in settings["report_types"]}
    unknown = [t for t in settings["rules"]["reject_types"] if t not in type_keys]
    return [f"Reject types must be report types; not found: {', '.join(unknown)}"] if unknown else []


def check_settings_change(changes: Any, current: Settings) -> tuple[dict[str, Any], list[str]]:
    """Returns the keys to save, or the problems. Whole keys only: no partial objects."""
    if not isinstance(changes, dict) or not changes:
        return {}, ["Send at least one setting to change"]
    unknown = sorted(key for key in changes if key not in CHECKS)
    if unknown:
        return {}, [f"Unknown setting: {', '.join(unknown)}"]
    problems = [problem for key, value in changes.items() for problem in CHECKS[key](value)]
    if not problems:
        problems = _check_together({**current, **changes})
    return ({}, problems) if problems else (changes, [])
