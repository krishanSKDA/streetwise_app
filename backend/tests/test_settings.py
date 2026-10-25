from streetwise.settings import DEFAULT_SETTINGS, merge_settings
from support import load_json


def test_defaults_match_the_example_config_file() -> None:
    assert DEFAULT_SETTINGS == load_json("streetwise.config.example.json")


def test_returns_the_defaults_when_nothing_is_stored() -> None:
    assert merge_settings({}) == DEFAULT_SETTINGS


def test_keeps_defaults_for_fields_a_stored_object_does_not_have_yet() -> None:
    merged = merge_settings({"triage": {"model_timeout_ms": 5000, "model_retries": 0}})
    assert merged["triage"] == {**DEFAULT_SETTINGS["triage"], "model_timeout_ms": 5000, "model_retries": 0}


def test_replaces_lists_and_plain_values_whole() -> None:
    merged = merge_settings({"sizes": ["s", "l"], "city": "Kandy"})
    assert (merged["sizes"], merged["city"]) == (["s", "l"], "Kandy")


def test_does_not_change_the_defaults() -> None:
    merge_settings({"triage": {"model": "other"}})
    assert DEFAULT_SETTINGS["triage"]["model"] != "other"
