"""The weekly city summary: every sentence linked to its reports, nothing beyond the data."""

from datetime import timedelta

from streetwise.app import handle
from streetwise.summary.facts import build_facts
from streetwise.summary.write import check_sentence
from streetwise.web import ApiRequest
from support import NOW, FakeAi, SqliteDatabase, make_services, new_report, raises, returns

REPORTED = [
    {"id": "SW-AAAAAA", "type": "pothole", "priority": 5, "zone": "Z-03", "status": "published", "created_at": "2026-10-20"},
    {"id": "SW-BBBBBB", "type": "pothole", "priority": 2, "zone": "Z-01", "status": "fixed", "created_at": "2026-10-21"},
    {"id": "SW-CCCCCC", "type": "rubbish", "priority": 1, "zone": "Z-03", "status": "published", "created_at": "2026-10-22"},
]
FACTS = build_facts(REPORTED, [{"id": "SW-BBBBBB"}], {"pothole": "Pothole", "rubbish": "Rubbish"},
                    {"Z-01": "Fort", "Z-03": "Borella"}, "2026-10-18", "2026-10-24")


def model_says(*sentences: dict) -> FakeAi:
    return FakeAi(returns({"response": {"sentences": list(sentences)}}))


async def summary(db: SqliteDatabase, ai: FakeAi | None = None, now=NOW):
    return (await handle(ApiRequest("GET", "/api/summary/weekly"), make_services(db, ai, now))).body


def test_a_sentence_links_to_the_reports_behind_the_facts_it_cites() -> None:
    sentence = check_sentence("Borella had 2 reports this week.", ["zone:Z-03"], FACTS)
    assert sentence == {"text": "Borella had 2 reports this week.", "report_ids": ["SW-AAAAAA", "SW-CCCCCC"]}


def test_a_number_the_facts_do_not_contain_is_refused() -> None:
    assert check_sentence("Borella had 7 reports this week.", ["zone:Z-03"], FACTS) is None
    assert check_sentence("3 reports came in, 2 in Borella.", ["reported"], FACTS) is None  # 2 is not in "reported"


def test_a_sentence_without_facts_or_with_unknown_facts_is_refused() -> None:
    assert check_sentence("The city is doing well.", [], FACTS) is None
    assert check_sentence("The city is doing well.", ["mood"], FACTS) is None


def test_the_urgent_total_is_its_own_fact_not_a_count_of_examples() -> None:
    many_urgent = [{"id": f"SW-U{i:05d}", "type": "flooding", "priority": 5, "zone": "Z-03", "status": "published",
                    "created_at": f"2026-10-2{i % 4}"} for i in range(8)]
    facts = build_facts(many_urgent, [], {}, {}, "2026-10-18", "2026-10-24")
    assert next(item for item in facts.items if item["key"] == "urgent")["count"] == 8
    assert sum(item["key"].startswith("urgent:") for item in facts.items) == 5  # only the top 5 as examples


def test_citations_repeated_at_the_end_are_removed_and_elsewhere_refused() -> None:
    assert check_sentence("3 reports came in. [reported]", ["reported"], FACTS)["text"] == "3 reports came in."
    assert check_sentence("Borella (zone:Z-03) had 2 reports.", ["zone:Z-03"], FACTS) is None
    assert check_sentence("[reported] 3 reports came in.", ["reported"], FACTS) is None


def test_dates_of_the_week_may_be_written() -> None:
    assert check_sentence("In the week to 24 October, 3 reports came in.", ["reported"], FACTS) is not None


async def test_the_model_writes_it_and_bad_sentences_are_dropped(db: SqliteDatabase) -> None:
    ai = model_says({"text": "Reports came in from several zones.", "facts": ["reported"]},
                    {"text": "Crews closed reports through the week.", "facts": ["fixed"]},
                    {"text": "999 reports were fixed.", "facts": ["fixed"]})
    body = await summary(db, ai)
    assert body["written_by"] == "model"
    assert [s["text"] for s in body["sentences"]] == ["Reports came in from several zones.",
                                                      "Crews closed reports through the week."]
    assert all(s["report_ids"] for s in body["sentences"])
    assert (body["from"], body["to"]) == ("2026-10-18", "2026-10-24")


async def test_rules_write_it_when_the_model_fails(db: SqliteDatabase) -> None:
    body = await summary(db, FakeAi(raises(RuntimeError("no allowance left"))))
    assert body["written_by"] == "rules"
    assert len(body["sentences"]) >= 2 and all(s["report_ids"] for s in body["sentences"])


async def test_rules_write_it_when_the_model_keeps_too_few_sentences(db: SqliteDatabase) -> None:
    ai = model_says({"text": "999 reports were fixed.", "facts": ["fixed"]})
    assert (await summary(db, ai))["written_by"] == "rules"


async def test_it_is_written_once_a_day_and_then_read_from_the_database(db: SqliteDatabase) -> None:
    first = await summary(db, FakeAi(raises(RuntimeError("down"))))
    second = await summary(db, FakeAi())  # a model call here would fail the comparison below
    assert first == second
    assert (await db.first("SELECT COUNT(*) AS n FROM summaries"))["n"] == 1


async def test_reports_waiting_for_a_person_are_never_in_it(db: SqliteDatabase) -> None:
    waiting = await new_report(db, priority=5, now=NOW - timedelta(days=1))
    body = await summary(db, FakeAi(raises(RuntimeError("down"))))
    assert all(waiting["id"] not in s["report_ids"] for s in body["sentences"])


async def test_a_quiet_week_has_no_sentences(db: SqliteDatabase) -> None:
    body = await summary(db, FakeAi(), now=NOW + timedelta(days=400))
    assert (body["sentences"], body["written_by"]) == ([], "rules")
