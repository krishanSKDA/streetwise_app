import math

import pytest

from streetwise.triage.validate_request import validate_triage_request

VALID = {
    "id": "r-0412",
    "text": "Deep pothole by the bus stop, a scooter nearly fell",
    "lat": 6.9147,
    "lng": 79.873,
    "reported_at": "2026-10-27T08:14:00+05:30",
    "photo_url": None,
}


def errors_for(body: object) -> list[str]:
    return validate_triage_request(body)[1]


def test_accepts_the_contract_example() -> None:
    assert validate_triage_request(VALID) == (VALID, [])


@pytest.mark.parametrize("stamp", ["2026-10-22T19:04+05:30", "2026-10-22T13:34:00.123Z", "2026-10-22T13:34:00Z"])
def test_accepts_date_times_with_or_without_seconds(stamp: str) -> None:
    assert errors_for({**VALID, "reported_at": stamp}) == []


def test_treats_a_missing_photo_url_as_null_and_ignores_unknown_fields() -> None:
    body = {key: value for key, value in VALID.items() if key != "photo_url"} | {"extra": "ignored"}
    assert validate_triage_request(body) == (VALID, [])


@pytest.mark.parametrize("body", [None, "text", 42, [VALID]])
def test_rejects_bodies_that_are_not_objects(body: object) -> None:
    assert errors_for(body) == ["body must be a JSON object"]


def test_reports_every_missing_required_field() -> None:
    assert len(errors_for({})) == 5


@pytest.mark.parametrize("field, value", [
    ("id", 42), ("id", "x" * 41), ("id", ""),
    ("text", "   "), ("text", "x" * 2001), ("text", None),
    ("lat", 91), ("lat", "6.9"), ("lat", True), ("lat", math.nan), ("lng", math.inf), ("lng", -181),
])
def test_rejects_wrong_types_and_out_of_range_values(field: str, value: object) -> None:
    assert len(errors_for({**VALID, field: value})) == 1


@pytest.mark.parametrize("stamp", ["2026-10-27T08:14:00", "yesterday", "2026-13-45T08:14+05:30", 1730000000])
def test_rejects_dates_without_an_offset_or_that_do_not_exist(stamp: object) -> None:
    assert len(errors_for({**VALID, "reported_at": stamp})) == 1


@pytest.mark.parametrize("url, problems", [
    ("https://example.com/p.jpg", 0), ("javascript:alert(1)", 1), ("not a url", 1), ("https://", 1),
])
def test_accepts_http_photo_urls_only(url: str, problems: int) -> None:
    assert len(errors_for({**VALID, "photo_url": url})) == problems


def test_trims_the_text() -> None:
    cleaned, _ = validate_triage_request({**VALID, "text": "  pothole here  "})
    assert cleaned is not None and cleaned["text"] == "pothole here"
