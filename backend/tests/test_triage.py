import time

import jsonschema

from streetwise.settings import DEFAULT_SETTINGS, Settings
from streetwise.triage.triage import TriageContext, triage_report
from streetwise.triage.types import TriageRequest
from support import FakeAi, hangs, load_json, raises, returns

ZONES = [{"id": z["id"], "polygon": z["polygon"]} for z in load_json("seed/zones.json")["zones"]]
RESPONSE_SCHEMA = load_json("contract/triage.response.schema.json")

REQUEST: TriageRequest = {
    "id": "r-0412",
    "text": "Deep pothole by the bus stop, a scooter nearly fell",
    "lat": 6.9147,
    "lng": 79.873,
    "reported_at": "2026-10-27T08:14:00+05:30",
    "photo_url": None,
}
GOOD = {"type": "pothole", "size": "medium", "priority": 3, "confidence": 0.9, "reason": "Pothole"}


def settings_with(**triage: object) -> Settings:
    return {**DEFAULT_SETTINGS, "triage": {**DEFAULT_SETTINGS["triage"], "model_timeout_ms": 50, **triage}}  # type: ignore[typeddict-item]


def context(ai: FakeAi, **triage: object) -> TriageContext:
    return TriageContext(ai=ai, settings=settings_with(**triage), zones=ZONES)


async def test_uses_the_model_decision_and_routes_it_by_the_rules() -> None:
    result = await triage_report(REQUEST, context(FakeAi(returns({"response": GOOD}))))
    assert result == {"id": "r-0412", **GOOD, "zone": "Z-03", "route": "publish", "triaged_by": "model"}


async def test_routes_by_the_rules_even_when_the_model_says_it_is_urgent() -> None:
    ai = FakeAi(returns({"response": {**GOOD, "priority": 5}}))
    assert (await triage_report(REQUEST, context(ai)))["route"] == "needs_approval"


async def test_falls_back_to_rules_when_the_model_fails_after_the_retry() -> None:
    ai = FakeAi(raises(RuntimeError("allowance used up")), raises(RuntimeError("still down")))
    result = await triage_report(REQUEST, context(ai, model_retries=1))
    assert result["triaged_by"] == "rules"
    assert len(ai.calls) == 2


async def test_falls_back_to_rules_when_the_model_hangs() -> None:
    started = time.monotonic()
    result = await triage_report(REQUEST, context(FakeAi(hangs(), hangs()), model_timeout_ms=30))
    assert result["triaged_by"] == "rules"
    assert time.monotonic() - started < 1


async def test_falls_back_to_rules_when_the_output_is_invalid() -> None:
    bad = returns({"response": {**GOOD, "priority": 9}})
    result = await triage_report(REQUEST, context(FakeAi(bad, bad)))
    assert result["triaged_by"] == "rules"


async def test_does_not_call_the_model_when_it_is_switched_off() -> None:
    ai = FakeAi()
    result = await triage_report(REQUEST, context(ai, model_enabled=False))
    assert result["triaged_by"] == "rules"
    assert ai.calls == []


async def test_uses_the_retry_when_the_first_attempt_fails() -> None:
    ai = FakeAi(raises(RuntimeError("blip")), returns({"response": GOOD}))
    result = await triage_report(REQUEST, context(ai, model_retries=1))
    assert result["triaged_by"] == "model"
    assert len(ai.calls) == 2


async def test_does_not_retry_when_too_little_time_is_left() -> None:
    clock = {"now": 0.0}

    async def slow_failure() -> None:
        clock["now"] += 7.0  # the first attempt used most of the 7.5 s budget
        raise RuntimeError("slow failure")

    ai = FakeAi(slow_failure, returns({"response": GOOD}))
    ctx = TriageContext(ai=ai, settings=settings_with(model_retries=1), zones=ZONES, clock=lambda: clock["now"])
    result = await triage_report(REQUEST, ctx)
    assert result["triaged_by"] == "rules"
    assert len(ai.calls) == 1


async def test_model_and_rules_results_both_match_the_contract_schema() -> None:
    by_model = await triage_report(REQUEST, context(FakeAi(returns({"response": GOOD}))))
    by_rules = await triage_report(REQUEST, context(FakeAi(), model_enabled=False))
    for result in (by_model, by_rules):
        jsonschema.validate(result, RESPONSE_SCHEMA)
