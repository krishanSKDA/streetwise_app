"""Input checks for staff and admin actions. Each raises a 400 with every problem listed."""

import re
from datetime import date
from typing import Any

from streetwise.settings import Settings
from streetwise.staff.passwords import MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH
from streetwise.web import ApiError

ROLES = ("staff", "admin")
EMAIL = re.compile(r"^[^@\s'\"]{1,64}@[A-Za-z0-9.-]{1,190}\.[A-Za-z]{2,}$")
REASON_LENGTH = (3, 200)
PAUSE_REASON_LENGTH = (3, 120)


def _fail(code: str, problems: list[str]) -> None:
    if problems:
        raise ApiError(400, code, "Please check the form", problems)


def _is_whole(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _text_problem(value: Any, name: str, length: tuple[int, int]) -> str | None:
    low, high = length
    if not isinstance(value, str) or not low <= len(value.strip()) <= high:
        return f"{name} must be {low} to {high} characters"
    return None


def check_reason(body: dict[str, Any]) -> str:
    """The reason a report is rejected. The citizen sees it on their follow page."""
    problem = _text_problem(body.get("reason"), "The reason", REASON_LENGTH)
    _fail("invalid_reason", [problem] if problem else [])
    return body["reason"].strip()


def check_edits(body: dict[str, Any], settings: Settings) -> dict[str, Any]:
    """Type, size and priority changes. Only the fields present in the body are changed."""
    problems, changes = [], {}
    if "type" in body:
        if body["type"] in {t["key"] for t in settings["report_types"]}:
            changes["type"] = body["type"]
        else:
            problems.append("type is not a known report type")
    if "size" in body:
        if body["size"] in settings["sizes"]:
            changes["size"] = body["size"]
        else:
            problems.append("size is not a known size")
    if "priority" in body:
        if _is_whole(body["priority"]) and 1 <= body["priority"] <= 5:
            changes["priority"] = body["priority"]
        else:
            problems.append("priority must be a whole number from 1 to 5")
    _fail("invalid_edit", problems)
    return changes


def check_zone_change(body: dict[str, Any], today: date) -> dict[str, Any]:
    """Pausing needs a reason and the date work restarts; resuming clears both."""
    status = body.get("status")
    if status == "active":
        return {"status": "active", "pause_reason": None, "paused_until": None}
    if status != "paused":
        _fail("invalid_zone", ["status must be active or paused"])

    problems = []
    reason_problem = _text_problem(body.get("pause_reason"), "The pause reason", PAUSE_REASON_LENGTH)
    if reason_problem:
        problems.append(reason_problem)
    try:
        until = date.fromisoformat(body.get("paused_until") or "")
        if until < today:
            problems.append("The pause date cannot be in the past")
    except (TypeError, ValueError):
        problems.append("The pause date must be a date like 2026-11-02")
    _fail("invalid_zone", problems)
    return {"status": "paused", "pause_reason": body["pause_reason"].strip(), "paused_until": body["paused_until"]}


def _password_problem(password: Any) -> str | None:
    if not isinstance(password, str) or not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
        return f"The password must be {MIN_PASSWORD_LENGTH} to {MAX_PASSWORD_LENGTH} characters"
    return None


def check_new_user(body: dict[str, Any]) -> tuple[str, str, str]:
    email, password, role = body.get("email"), body.get("password"), body.get("role")
    problems = []
    if not isinstance(email, str) or len(email) > 254 or not EMAIL.match(email.strip()):
        problems.append("Enter a valid email address")
    if problem := _password_problem(password):
        problems.append(problem)
    if role not in ROLES:
        problems.append("role must be staff or admin")
    _fail("invalid_user", problems)
    return email.strip().lower(), password, role


def check_user_change(body: dict[str, Any]) -> dict[str, Any]:
    """Role, active (false removes the person's access) and a new password."""
    problems, changes = [], {}
    if "role" in body:
        if body["role"] in ROLES:
            changes["role"] = body["role"]
        else:
            problems.append("role must be staff or admin")
    if "active" in body:
        if isinstance(body["active"], bool):
            changes["active"] = int(body["active"])
        else:
            problems.append("active must be true or false")
    if "password" in body:
        if problem := _password_problem(body["password"]):
            problems.append(problem)
        else:
            changes["password"] = body["password"]
    if not changes and not problems:
        problems.append("Nothing to change")
    _fail("invalid_user", problems)
    return changes
