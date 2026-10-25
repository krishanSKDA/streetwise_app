import json

import pytest

from streetwise.triage.parse_decision import parse_decision

TYPES = ["pothole", "street_light", "flooding", "rubbish", "not_relevant"]
SIZES = ["small", "medium", "large"]
GOOD = {"type": "pothole", "size": "medium", "priority": 3, "confidence": 0.9, "reason": "Pothole"}


def parse(output: object):
    return parse_decision(output, TYPES, SIZES)


def test_reads_llama_style_output_with_an_object() -> None:
    assert parse({"response": GOOD}) == GOOD


def test_reads_openai_style_output_with_json_in_a_fenced_string() -> None:
    content = "```json\n" + json.dumps(GOOD) + "\n```"
    assert parse({"choices": [{"message": {"content": content}}]}) == GOOD


@pytest.mark.parametrize("bad", [
    {**GOOD, "priority": 9}, {**GOOD, "priority": 3.5}, {**GOOD, "priority": True},
    {**GOOD, "type": "graffiti"}, {**GOOD, "size": "huge"},
    {**GOOD, "confidence": 1.5}, {**GOOD, "confidence": "high"}, {**GOOD, "reason": " "},
])
def test_refuses_values_outside_the_allowed_ones(bad: dict) -> None:
    assert parse({"response": bad}) is None


@pytest.mark.parametrize("output", [
    {"response": "Sure! priority 1"}, {"response": None}, {"choices": []}, None, "text",
    {"response": '{"type": "pothole", "size": "medium", "priority": NaN, "confidence": 0.9, "reason": "x"}'},
])
def test_refuses_output_that_is_not_a_decision(output: object) -> None:
    assert parse(output) is None


def test_cuts_the_reason_to_the_contract_limit() -> None:
    decision = parse({"response": {**GOOD, "reason": "x" * 500}})
    assert decision is not None and len(decision["reason"]) == 200
