"""Checks a new report from the public form. Messages are written for citizens."""

from dataclasses import dataclass
from typing import Any

from streetwise.reports.photos import Photo, parse_photo
from streetwise.triage.validate_request import is_number_in_range

MIN_TEXT = 10
MAX_TEXT = 500


@dataclass(frozen=True)
class NewReport:
    text: str
    lat: float
    lng: float
    photo: Photo | None


def _check_text(value: Any) -> str | None:
    if not isinstance(value, str):
        return "Please describe the problem"
    length = len(value.strip())
    if length < MIN_TEXT:
        return f"Please describe the problem in at least {MIN_TEXT} characters"
    if length > MAX_TEXT:
        return f"Please keep the description to {MAX_TEXT} characters or fewer"
    return None


def _check_location(lat: Any, lng: Any, bounds: list[list[float]]) -> str | None:
    """bounds is the configured map area: [[west, south], [east, north]]."""
    if not is_number_in_range(lat, -90, 90) or not is_number_in_range(lng, -180, 180):
        return "Please place the pin on the map"
    (west, south), (east, north) = bounds
    if not (south <= lat <= north and west <= lng <= east):
        return "The pin must be inside the city area shown on the map"
    return None


def validate_new_report(body: Any, bounds: list[list[float]]) -> tuple[NewReport | None, list[str]]:
    if not isinstance(body, dict):
        return None, ["The form could not be read; please try again"]

    photo, photo_error = (None, None) if body.get("photo") in (None, "") else parse_photo(body["photo"])
    errors = [
        error for error in (
            _check_text(body.get("text")),
            _check_location(body.get("lat"), body.get("lng"), bounds),
            photo_error,
        ) if error is not None
    ]
    if errors:
        return None, errors
    return NewReport(text=body["text"].strip(), lat=body["lat"], lng=body["lng"], photo=photo), []
