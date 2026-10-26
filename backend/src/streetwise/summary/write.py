"""Writes the weekly summary: the model when it can, plain rules when it cannot.

Every sentence is checked before it is kept: it must cite facts that exist, and every
number it writes must come from those facts. That is how "says nothing the data does not
contain" is enforced, rather than hoped for. Numbers written as words are not caught.
"""

import asyncio
import json
import re
from datetime import date
from typing import Any, TypedDict

from streetwise.log import log
from streetwise.settings import TriageSettings
from streetwise.summary.facts import Facts, numbers_in
from streetwise.triage.parse_decision import content_to_dict, extract_content
from streetwise.triage.types import AiRunner

MAX_SENTENCES = 4
MIN_MODEL_SENTENCES = 2
TEXT_LENGTH = (10, 240)
# Written once a day and stored, so a reader rarely waits for this.
SUMMARY_TIMEOUT_SECONDS = 8.0
NUMBER = re.compile(r"\d+(?:\.\d+)?")
# The model sometimes repeats its citations at the end, like "… fixed. [reported, fixed]".
# That tail adds nothing, so it is removed; citations anywhere else get the sentence refused.
CITATION_TAIL = re.compile(r"\s*\[[^\]]*\]\s*$")

SYSTEM_PROMPT = """You write a short weekly summary of city maintenance reports for the public.
Use only the facts given as JSON. Each fact has a key.
Rules:
- Write 2 to 4 plain sentences, at most 30 words each.
- Every sentence lists in "facts" the keys of the facts it is based on.
- Only write numbers that appear in the facts you cite. Never write report ids or fact keys in the text.
- Add nothing that is not in the facts: no causes, advice, places or opinions.
Answer with JSON only."""

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "sentences": {
            "type": "array",
            "maxItems": MAX_SENTENCES,
            "items": {
                "type": "object",
                "properties": {"text": {"type": "string"}, "facts": {"type": "array", "items": {"type": "string"}}},
                "required": ["text", "facts"],
            },
        },
    },
    "required": ["sentences"],
}


class Sentence(TypedDict):
    text: str
    report_ids: list[str]


def _day_numbers(day: str) -> set[str]:
    year, month, day_of_month = day.split("-")
    return {year, month, day_of_month, str(int(month)), str(int(day_of_month))}


def check_sentence(text: Any, keys: Any, facts: Facts) -> Sentence | None:
    """The sentence with the report ids behind it, or None if it cites an unknown fact
    or writes a number its facts do not contain."""
    if not isinstance(text, str):
        return None
    text = CITATION_TAIL.sub("", text).strip()
    if not TEXT_LENGTH[0] <= len(text) <= TEXT_LENGTH[1]:
        return None
    if not isinstance(keys, list) or not keys or not all(isinstance(k, str) and k in facts.report_ids for k in keys):
        return None
    if "[" in text or any(key in text for key in facts.report_ids if ":" in key):
        return None  # the model copied its citations into the sentence
    allowed = _day_numbers(facts.first_day) | _day_numbers(facts.last_day)
    for item in facts.items:
        if item["key"] in keys:
            allowed |= numbers_in(item)
    if any(number not in allowed for number in NUMBER.findall(text)):
        return None
    report_ids = list(dict.fromkeys(report_id for key in keys for report_id in facts.report_ids[key]))
    return {"text": text, "report_ids": report_ids}


def _first(facts: Facts, prefix: str) -> dict[str, Any] | None:
    return next((item for item in facts.items if item["key"].startswith(prefix)), None)


def rules_summary(facts: Facts) -> list[Sentence]:
    """The same checks apply to these sentences as to the model's."""
    week_end = date.fromisoformat(facts.last_day).strftime("%d %B").lstrip("0")
    drafts: list[tuple[str, list[str]]] = []
    if reported := _first(facts, "reported"):
        drafts.append((f"{reported['count']} reports were received in the week to {week_end}.", ["reported"]))
    if fixed := _first(facts, "fixed"):
        drafts.append((f"{fixed['count']} reports were fixed in the same week.", ["fixed"]))
    if top_type := _first(facts, "type:"):
        drafts.append((f"The most common problem was {top_type['type'].lower()}, with {top_type['count']} reports.",
                       [top_type["key"]]))
    if urgent := _first(facts, "urgent:"):
        drafts.append((f"The most urgent open report is a priority {urgent['priority']} "
                       f"{urgent['type'].lower()} problem in {urgent['zone']}.", [urgent["key"]]))
    elif top_zone := _first(facts, "zone:"):
        drafts.append((f"{top_zone['zone']} had the most reports, {top_zone['count']}.", [top_zone["key"]]))
    checked = (check_sentence(text, keys, facts) for text, keys in drafts[:MAX_SENTENCES])
    return [sentence for sentence in checked if sentence]


def build_inputs(facts: Facts) -> dict[str, Any]:
    week = {"week": f"{facts.first_day} to {facts.last_day}", "facts": facts.items}
    return {
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": json.dumps(week)}],
        "response_format": {"type": "json_schema", "json_schema": RESPONSE_SCHEMA},
        "max_tokens": 400,
        "temperature": 0.2,
        "chat_template_kwargs": {"enable_thinking": False},
    }


async def model_summary(facts: Facts, ai: AiRunner, model: str) -> list[Sentence] | None:
    """One bounded attempt. None when it fails or fewer than 2 sentences pass the checks."""
    try:
        output = await asyncio.wait_for(ai.run(model, build_inputs(facts)), timeout=SUMMARY_TIMEOUT_SECONDS)
    except Exception as error:  # timeout, allowance used up, network
        log("summary_model_failed", error=type(error).__name__)
        return None
    value = content_to_dict(extract_content(output))
    offered = value.get("sentences") if value else None
    if not isinstance(offered, list):
        log("summary_model_invalid")
        return None
    checked = (check_sentence(s.get("text"), s.get("facts"), facts) for s in offered[:MAX_SENTENCES] if isinstance(s, dict))
    kept = [sentence for sentence in checked if sentence]
    log("summary_model", offered=len(offered), kept=len(kept))
    return kept if len(kept) >= MIN_MODEL_SENTENCES else None


async def write_summary(facts: Facts, ai: AiRunner, triage: TriageSettings) -> tuple[list[Sentence], str]:
    """(sentences, written_by). A week with no public reports gets no sentences."""
    if facts.items and triage["model_enabled"]:
        sentences = await model_summary(facts, ai, triage["model"])
        if sentences:
            return sentences, "model"
    return rules_summary(facts), "rules"
