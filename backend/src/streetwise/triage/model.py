import asyncio
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from streetwise.log import log
from streetwise.settings import ReportType, TriageSettings
from streetwise.triage.parse_decision import parse_decision
from streetwise.triage.prompt import build_response_schema, build_system_prompt, build_user_prompt
from streetwise.triage.types import AiRunner, Decision

# An attempt with less time than this left is not worth starting.
MIN_ATTEMPT_SECONDS = 1.5
MAX_OUTPUT_TOKENS = 200


@dataclass
class ModelCall:
    ai: AiRunner
    settings: TriageSettings
    types: list[ReportType]
    sizes: list[str]
    deadline: float  # time.monotonic() value every attempt must finish before
    clock: Callable[[], float] = field(default=time.monotonic)


def build_inputs(text: str, types: list[ReportType], sizes: list[str]) -> dict[str, Any]:
    return {
        "messages": [
            {"role": "system", "content": build_system_prompt(types, sizes)},
            {"role": "user", "content": build_user_prompt(text)},
        ],
        "response_format": {"type": "json_schema", "json_schema": build_response_schema(types, sizes)},
        "max_tokens": MAX_OUTPUT_TOKENS,
        "temperature": 0,
        # Gemma 4 reasons by default, which costs time and tokens; other models ignore this.
        "chat_template_kwargs": {"enable_thinking": False},
    }


async def ask_model(text: str, call: ModelCall) -> Decision | None:
    """Tries the model up to 1 + model_retries times inside the deadline. Returns None
    when every attempt failed, timed out or gave invalid output; the caller falls back."""
    model = call.settings["model"]
    timeout = call.settings["model_timeout_ms"] / 1000
    inputs = build_inputs(text, call.types, call.sizes)
    allowed_types = [t["key"] for t in call.types]

    for attempt in range(1, call.settings["model_retries"] + 2):
        time_left = call.deadline - call.clock()
        if time_left < MIN_ATTEMPT_SECONDS:
            log("model_attempt_skipped", attempt=attempt, time_left=round(time_left, 2))
            break
        started = call.clock()
        try:
            output = await asyncio.wait_for(call.ai.run(model, inputs), timeout=min(timeout, time_left))
        except Exception as error:  # timeout, allowance used up, network: all fall through to a retry
            log("model_attempt_failed", attempt=attempt, model=model, error=type(error).__name__,
                seconds=round(call.clock() - started, 2))
            continue
        decision = parse_decision(output, allowed_types, call.sizes)
        log("model_attempt", attempt=attempt, model=model, valid=decision is not None,
            seconds=round(call.clock() - started, 2))
        if decision is not None:
            return decision
    return None
