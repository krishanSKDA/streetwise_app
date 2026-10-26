import json
import math
from typing import Any

from streetwise.triage.types import Decision

MAX_REASON_LENGTH = 200


def extract_content(output: Any) -> Any:
    """Workers AI models answer in different shapes: {"response": dict | str} for
    Llama, OpenAI-style {"choices": [{"message": {"content": ...}}]} for Gemma."""
    if not isinstance(output, dict):
        return output
    if "response" in output:
        return output["response"]
    try:
        return output["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return None


def content_to_dict(content: Any) -> dict[str, Any] | None:
    """The JSON object in a model answer, whether it came as a dict or as text."""
    if isinstance(content, dict):
        return content
    if not isinstance(content, str):
        return None
    start, end = content.find("{"), content.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        value = json.loads(content[start : end + 1])
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def _is_number(value: Any) -> bool:
    # json.loads accepts NaN and Infinity, so finiteness is checked too.
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def parse_decision(output: Any, allowed_types: list[str], allowed_sizes: list[str]) -> Decision | None:
    """Strict: anything outside the allowed values means the model output is not used.
    This is also the defence against prompt injection changing the output shape."""
    value = content_to_dict(extract_content(output))
    if value is None:
        return None

    kind, size = value.get("type"), value.get("size")
    priority, confidence, reason = value.get("priority"), value.get("confidence"), value.get("reason")

    if kind not in allowed_types or size not in allowed_sizes:
        return None
    if not _is_number(priority) or priority != int(priority) or not 1 <= priority <= 5:
        return None
    if not _is_number(confidence) or not 0 <= confidence <= 1:
        return None
    if not isinstance(reason, str) or not reason.strip():
        return None

    return {
        "type": kind,
        "size": size,
        "priority": int(priority),
        "confidence": float(confidence),
        "reason": reason.strip()[:MAX_REASON_LENGTH],
    }
