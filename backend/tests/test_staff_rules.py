"""The pure staff rules: status changes, duplicates, queue reasons and settings checks."""

import copy

import pytest

from streetwise.settings import DEFAULT_SETTINGS
from streetwise.staff.duplicates import distance_m, likely_duplicates, similarity
from streetwise.staff.queue import queue_reasons
from streetwise.staff.review import next_status
from streetwise.staff.settings_check import check_settings_change
from streetwise.web import ApiError


@pytest.mark.parametrize("action, current, expected", [
    ("approve", "needs_review", "published"),
    ("approve", "rejected", "published"),
    ("reject", "needs_review", "rejected"),
    ("merge", "published", "merged"),
    ("in_progress", "published", "in_progress"),
    ("fixed", "in_progress", "fixed"),
    ("fixed", "published", "fixed"),
])
def test_allowed_status_changes(action: str, current: str, expected: str) -> None:
    assert next_status(action, current) == expected


@pytest.mark.parametrize("action, current", [
    ("fixed", "needs_review"),  # nothing reaches the public without passing the rules or a person
    ("in_progress", "needs_review"),
    ("in_progress", "rejected"),
    ("approve", "fixed"),
    ("approve", "merged"),
    ("merge", "merged"),
    ("reject", "fixed"),
])
def test_refused_status_changes(action: str, current: str) -> None:
    with pytest.raises(ApiError) as refused:
        next_status(action, current)
    assert refused.value.status == 409


def test_distance_at_street_scale() -> None:
    assert 105 < distance_m(6.935, 79.85, 6.936, 79.85) < 115  # 0.001 degrees of latitude is about 111 m


def test_similarity_counts_shared_meaningful_words() -> None:
    assert similarity("Pothole at the post office", "Big pothole by the post office") == pytest.approx(0.75)
    assert similarity("Street light out", "Rubbish bags piled up") == 0.0
    assert similarity("the and", "the and") == 0.0  # stop words alone are not a match


def _report(id: str, text: str, lat: float = 6.935, lng: float = 79.85) -> dict:
    return {"id": id, "text": text, "lat": lat, "lng": lng}


def test_a_duplicate_must_be_close_and_say_the_same_thing() -> None:
    new = _report("new", "Deep pothole outside the post office")
    candidates = [
        _report("same", "Pothole near the post office", lat=6.9352),
        _report("far", "Deep pothole outside the post office", lat=6.95),  # same words, 1.6 km away
        _report("different", "Street light out", lat=6.9351),
        new,
    ]
    assert [d["id"] for d in likely_duplicates(new, candidates)] == ["same"]


RULES = DEFAULT_SETTINGS["rules"]


@pytest.mark.parametrize("report, duplicate, expected", [
    ({"priority": 4, "confidence": 0.9, "type": "pothole"}, False, ["high_priority"]),
    ({"priority": 2, "confidence": 0.69, "type": "pothole"}, False, ["low_confidence"]),
    ({"priority": 5, "confidence": 0.5, "type": "not_relevant"}, True,
     ["high_priority", "low_confidence", "not_relevant", "possible_duplicate"]),
    ({"priority": 3, "confidence": 0.7, "type": "flooding"}, False, []),
])
def test_queue_reasons_follow_the_thresholds(report: dict, duplicate: bool, expected: list[str]) -> None:
    assert queue_reasons(report, RULES, duplicate) == expected


def _settings() -> dict:
    return copy.deepcopy(DEFAULT_SETTINGS)


@pytest.mark.parametrize("change", [
    {"rules": {**RULES, "approval_priority_at_or_above": 6}},
    {"rules": {**RULES, "approval_confidence_below": 1.5}},
    {"rules": {**RULES, "approval_priority_at_or_above": True}},
    {"rules": {**RULES, "reject_types": ["spam"]}},
    {"report_types": [{"key": "Pot Hole", "label": "Pothole"}, {"key": "not_relevant", "label": "x"}]},
    {"report_types": [{"key": "pothole", "label": ""}, {"key": "not_relevant", "label": "x"}]},
    {"report_types": [{"key": "pothole", "label": "a"}, {"key": "pothole", "label": "b"},
                      {"key": "not_relevant", "label": "x"}]},
    {"sizes": []},
    {"metrics": {"open": "open"}},
    {"map": {**DEFAULT_SETTINGS["map"], "center": [80.5, 7.5]}},  # outside the map area
    {"map": {**DEFAULT_SETTINGS["map"], "bounds": [[79.9, 6.9], [79.8, 6.8]]}},
    {"triage": {**DEFAULT_SETTINGS["triage"], "model_timeout_ms": 9000}},
    {"triage": {**DEFAULT_SETTINGS["triage"], "model": "gpt-4"}},
    {"city": ""},
    {"secret_key": "x"},
    {},
])
def test_bad_settings_are_refused(change: dict) -> None:
    saved, problems = check_settings_change(change, _settings())
    assert saved == {} and problems


def test_good_settings_are_accepted() -> None:
    change = {"rules": {**RULES, "approval_priority_at_or_above": 3, "approval_confidence_below": 0.8},
              "sizes": ["small", "medium", "large", "huge"], "city": "Kandy"}
    assert check_settings_change(change, _settings()) == (change, [])
