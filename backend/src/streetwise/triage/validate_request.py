"""Checks a POST /api/triage body. Returns the cleaned request, or the list of problems."""

import math
import re
from datetime import datetime
from typing import Any
from urllib.parse import urlparse

from streetwise.triage.types import TriageRequest

MAX_ID_LENGTH = 40
MAX_TEXT_LENGTH = 2000
MAX_URL_LENGTH = 2048

# ISO 8601 with an offset. Seconds are optional: the labelled data has "2026-10-22T19:04+05:30".
DATE_TIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,6})?)?(Z|[+-]\d{2}:\d{2})$")


def is_number_in_range(value: Any, low: float, high: float) -> bool:
    # bool is a subclass of int in Python, so True must not pass as 1.
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(value) and low <= value <= high


def is_date_time(value: Any) -> bool:
    if not isinstance(value, str) or not DATE_TIME.match(value):
        return False
    try:
        datetime.fromisoformat(value)
    except ValueError:
        return False
    return True


def is_http_url(value: str) -> bool:
    if len(value) > MAX_URL_LENGTH:
        return False
    parts = urlparse(value)
    return parts.scheme in ("http", "https") and bool(parts.netloc)


def _check_id(value: Any) -> str | None:
    if not isinstance(value, str) or not 1 <= len(value) <= MAX_ID_LENGTH:
        return f"id must be a string of 1 to {MAX_ID_LENGTH} characters"
    return None


def _check_text(value: Any) -> str | None:
    if not isinstance(value, str) or not value.strip() or len(value) > MAX_TEXT_LENGTH:
        return f"text must be a non-empty string of at most {MAX_TEXT_LENGTH} characters"
    return None


def _check_photo_url(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not is_http_url(value):
        return "photo_url must be null or an http(s) URL"
    return None


def validate_triage_request(body: Any) -> tuple[TriageRequest | None, list[str]]:
    """Unknown extra fields are ignored rather than rejected, so a marker that sends one
    more field still gets a decision. Everything the contract names is checked."""
    if not isinstance(body, dict):
        return None, ["body must be a JSON object"]

    checks = [
        _check_id(body.get("id")),
        _check_text(body.get("text")),
        None if is_number_in_range(body.get("lat"), -90, 90) else "lat must be a number from -90 to 90",
        None if is_number_in_range(body.get("lng"), -180, 180) else "lng must be a number from -180 to 180",
        None if is_date_time(body.get("reported_at")) else "reported_at must be an ISO 8601 date-time with an offset",
        _check_photo_url(body.get("photo_url")),
    ]
    errors = [error for error in checks if error is not None]
    if errors:
        return None, errors

    return {
        "id": body["id"],
        "text": body["text"].strip(),
        "lat": body["lat"],
        "lng": body["lng"],
        "reported_at": body["reported_at"],
        "photo_url": body.get("photo_url"),
    }, []
