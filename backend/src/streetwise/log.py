"""Structured logs: one JSON line per event. Never pass report text or personal data."""

import json


def log(event: str, **fields: object) -> None:
    print(json.dumps({"event": event, **fields}, default=str))
