from streetwise.settings import RoutingRules
from streetwise.triage.route import decide_route
from streetwise.triage.types import Decision

RULES: RoutingRules = {"approval_priority_at_or_above": 4, "approval_confidence_below": 0.7, "reject_types": ["not_relevant"]}


def decision(**overrides: object) -> Decision:
    base: Decision = {"type": "pothole", "size": "medium", "priority": 3, "confidence": 0.9, "reason": "test"}
    return {**base, **overrides}  # type: ignore[typeddict-item]


def test_publishes_a_confident_ordinary_report() -> None:
    assert decide_route(decision(), RULES) == "publish"


def test_sends_priority_4_and_5_to_a_person() -> None:
    assert decide_route(decision(priority=4), RULES) == "needs_approval"
    assert decide_route(decision(priority=5), RULES) == "needs_approval"


def test_sends_low_confidence_to_a_person_and_publishes_exactly_at_the_threshold() -> None:
    assert decide_route(decision(confidence=0.69), RULES) == "needs_approval"
    assert decide_route(decision(confidence=0.7), RULES) == "publish"


def test_rejects_not_relevant() -> None:
    assert decide_route(decision(type="not_relevant", priority=1), RULES) == "reject"


def test_rejects_not_relevant_even_at_high_priority_and_low_confidence() -> None:
    assert decide_route(decision(type="not_relevant", priority=5, confidence=0.1), RULES) == "reject"


def test_reads_the_thresholds_from_settings() -> None:
    strict: RoutingRules = {**RULES, "approval_priority_at_or_above": 3, "approval_confidence_below": 0.95}
    assert decide_route(decision(priority=3), strict) == "needs_approval"
    assert decide_route(decision(priority=2, confidence=0.9), strict) == "needs_approval"
