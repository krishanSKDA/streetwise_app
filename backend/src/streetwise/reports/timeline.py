"""Turns a report's events into the steps a citizen sees on the follow page.
Staff identities are never shown: a person's step says "a staff member"."""

import json
from typing import Any

STATUS_STEPS = {
    "needs_review": "Waiting for a staff member to check it",
    "published": "Published on the public map",
    "in_progress": "A crew is working on it",
    "fixed": "Fixed",
    "rejected": "Not taken forward",
    "merged": "Merged into another report about the same problem",
}

TRIAGED_BY = {"model": "the AI", "rules": "keyword rules"}


def _by(event: dict[str, Any]) -> str:
    return "a staff member" if event["actor_type"] == "person" else "Streetwise"


def _triage_step(event: dict[str, Any], type_labels: dict[str, str]) -> dict[str, Any]:
    triage = json.loads(event["new_value"])
    label = type_labels.get(triage["type"], triage["type"])
    return {
        "step": "triaged",
        "title": f"Sorted as {label}, priority {triage['priority']}",
        "detail": f"Decided by {TRIAGED_BY.get(triage['triaged_by'], triage['triaged_by'])}",
        "at": event["created_at"],
    }


def _status_step(event: dict[str, Any]) -> dict[str, Any] | None:
    status = event["new_value"]
    if status not in STATUS_STEPS:
        return None
    detail = event["note"] if status in ("rejected", "merged") and event.get("note") else f"By {_by(event)}"
    return {"step": status, "title": STATUS_STEPS[status], "detail": detail, "at": event["created_at"]}


def _edit_step(event: dict[str, Any], type_labels: dict[str, str]) -> dict[str, Any]:
    value = type_labels.get(event["new_value"], event["new_value"])
    return {
        "step": "edited",
        "title": f"{event['field'].capitalize()} changed to {value}",
        "detail": f"By {_by(event)}",
        "at": event["created_at"],
    }


def build_timeline(events: list[dict[str, Any]], type_labels: dict[str, str]) -> list[dict[str, Any]]:
    steps: list[dict[str, Any]] = []
    for event in events:
        action = event["action"]
        if action == "received":
            steps.append({"step": "received", "title": "Received", "detail": "Thank you for reporting",
                          "at": event["created_at"]})
        elif action == "triaged":
            steps.append(_triage_step(event, type_labels))
        elif action == "status":
            step = _status_step(event)
            if step:
                steps.append(step)
        elif action == "edited" and event["field"] in ("type", "priority"):
            steps.append(_edit_step(event, type_labels))
    return steps
