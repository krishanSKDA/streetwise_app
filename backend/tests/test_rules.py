import pytest

from streetwise.triage.rules import classify_by_rules


@pytest.mark.parametrize("text, expected", [
    ("Big pothole on the main road", "pothole"),
    ("Street light out on our lane", "street_light"),
    ("Flood water on the road after the rain", "flooding"),
    ("Garbage bags dumped by the wall", "rubbish"),
])
def test_classifies_each_maintenance_type_from_keywords(text: str, expected: str) -> None:
    assert classify_by_rules(text)["type"] == expected


def test_understands_common_sinhala_and_tamil_words() -> None:
    assert classify_by_rules("Wathura full on the road")["type"] == "flooding"
    assert classify_by_rules("Kunu godak lane eke")["type"] == "rubbish"


def test_lets_a_strong_keyword_win_over_a_weak_one() -> None:
    assert classify_by_rules("Pothole filled with water outside the hospital")["type"] == "pothole"


def test_marks_text_without_maintenance_keywords_as_not_relevant() -> None:
    decision = classify_by_rules("Can you tell me the bus timetable to Kandy?")
    assert (decision["type"], decision["priority"]) == ("not_relevant", 1)


def test_gives_danger_priority_5_and_hazards_near_people_priority_4() -> None:
    assert classify_by_rules("Live wire sparking from the lamp post")["priority"] == 5
    assert classify_by_rules("Pothole near the school gate")["priority"] == 4


def test_gives_cosmetic_or_still_working_problems_priority_1() -> None:
    assert classify_by_rules("Light flickering at the corner but still on")["priority"] == 1


@pytest.mark.parametrize("text", ["pothole", "water", "Garbage bags dumped by the wall, rubbish everywhere, rats"])
def test_keeps_confidence_modest_so_unclear_decisions_reach_a_person(text: str) -> None:
    assert 0 < classify_by_rules(text)["confidence"] <= 0.75


def test_always_says_the_rules_decided() -> None:
    assert "keyword rules" in classify_by_rules("Test test 123")["reason"]
    assert "keyword rules" in classify_by_rules("Pothole")["reason"]
