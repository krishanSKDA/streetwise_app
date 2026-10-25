"""The fallback when the model is off, slow or wrong: keyword rules that produce the
same Decision shape. Keywords include common Sinhala and Tamil words written in
English letters (wathura = water, kunu = rubbish, eka = "the", thanni = water...).
"""

import re

from streetwise.triage.types import Decision

TYPE_KEYWORDS: dict[str, list[str]] = {
    "pothole": [
        "pothole", "pot hole", "crack", "road broken", "broken road", "road eka", "bump", "dip in the road",
        "uneven", "manhole", "sinkhole", "collapsed", "cave in", "railing", "pavement", "footpath broken",
        "asphalt", "tarmac", "road surface", "wala", "kuzhi", "patch",
    ],
    "street_light": [
        "street light", "streetlight", "lamp", "light out", "lights out", "lights on", "light is out",
        "bulb", "flicker", "dark", "dim", "lamp post", "live wire", "sparking", "pole", "pahana",
        "vilakku", "light stays on", "light on all day",
    ],
    "flooding": [
        "flood", "water", "wathura", "thanni", "drain", "gully", "underpass filling", "waterlogged",
        "water logged", "overflowing canal", "canal overflow", "storm drain", "grate", "rain", "wet",
        "stagnant", "puddle", "submerged", "bokku",
    ],
    "rubbish": [
        "rubbish", "garbage", "trash", "litter", "bin", "dump", "dumped", "waste", "bags", "mattress",
        "burning", "smoke", "broken glass", "glass", "nails", "scrap", "rotting", "rats", "kunu", "kuppai",
        "debris", "left a", "fly tipping", "carcass", "dead dog", "dead animal",
    ],
}

# A stronger signal wins when keywords from two types appear ("pothole filled with water").
PRIMARY_KEYWORDS: dict[str, list[str]] = {
    "pothole": ["pothole", "manhole", "road eka", "crack", "railing", "collapsed"],
    "street_light": ["street light", "streetlight", "lamp", "live wire", "bulb"],
    "flooding": ["flood", "wathura", "storm drain", "underpass filling", "grate", "drain"],
    "rubbish": ["rubbish", "garbage", "kunu", "kuppai", "dumped", "burning", "nails", "broken glass"],
}

PRIORITY_5 = [
    "live wire", "sparking", "electrocut", "collapsed", "cave in", "fallen pole", "pole fell", "cannot cross",
    "can't cross", "impassable", "stalled", "trapped", "stuck in", "waist deep", "knee deep", "chest deep",
    "drop of", "railing missing", "missing a section", "manhole cover missing", "cover missing", "open hole",
    "road blocked", "main road blocked", "grate missing", "fallen tree", "fire",
]

PRIORITY_4 = [
    "nearly", "almost", "near miss", "accident", "school", "hospital", "clinic", "bus stop", "bus stand",
    "bus halt", "children", "kids", "rising", "toward homes", "towards homes", "toward the houses",
    "next to the houses", "into houses", "smoke", "burning", "ambulance", "nails", "injur", "patients",
    "all out",
]

PRIORITY_3 = [
    "busy", "junction", "roundabout", "main road", "rats", "overflowing", "week", "weeks", "underpass",
    "motorbikes", "three wheelers", "swerving", "braking", "market", "steps", "broken glass", "rotting",
]

PRIORITY_1 = [
    "cosmetic", "still on", "still working", "but still", "slightly", "little", "only noticeable",
    "stays on all day", "wasting power", "chair", "lid broken", "faded", "minor",
]

LARGE_HINTS = ["whole road", "entire", "all out", "market", "full", "cannot cross", "stalled", "drop of"]
SMALL_HINTS = ["one ", "single", "small", "little", "slightly", "a chair", "lid", "lamp at", "light at"]


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower())


def _count_matches(text: str, keywords: list[str]) -> int:
    return sum(1 for keyword in keywords if keyword in text)


def _has_any(text: str, keywords: list[str]) -> bool:
    return any(keyword in text for keyword in keywords)


def _score_types(text: str) -> list[tuple[str, int]]:
    scores = [
        (issue, _count_matches(text, words) + 2 * _count_matches(text, PRIMARY_KEYWORDS[issue]))
        for issue, words in TYPE_KEYWORDS.items()
    ]
    return sorted(scores, key=lambda pair: pair[1], reverse=True)


def _pick_priority(text: str) -> int:
    if _has_any(text, PRIORITY_5):
        return 5
    if _has_any(text, PRIORITY_4):
        return 4
    if _has_any(text, PRIORITY_1):
        return 1
    if _has_any(text, PRIORITY_3):
        return 3
    return 2


def _pick_size(text: str, priority: int) -> str:
    if priority == 5 or _has_any(text, LARGE_HINTS):
        return "large"
    if priority == 1 or _has_any(text, SMALL_HINTS):
        return "small"
    return "medium"


def _pick_confidence(best: int, runner_up: int) -> float:
    """How clear the keyword evidence is, kept modest: a keyword match is weaker
    evidence than a model reading, so unclear cases go to a person."""
    if best >= 3 and best - runner_up >= 2:
        return 0.75
    if best - runner_up >= 1:
        return 0.6
    return 0.45


def classify_by_rules(raw_text: str) -> Decision:
    text = _normalise(raw_text)
    (best_type, best_score), (_, runner_up_score) = _score_types(text)[:2]

    if best_score == 0:
        return {
            "type": "not_relevant",
            "size": "small",
            "priority": 1,
            "confidence": 0.5,
            "reason": "No maintenance keywords found (keyword rules)",
        }

    priority = _pick_priority(text)
    return {
        "type": best_type,
        "size": _pick_size(text, priority),
        "priority": priority,
        "confidence": _pick_confidence(best_score, runner_up_score),
        "reason": f"Matched {best_type.replace('_', ' ')} keywords, priority {priority} (keyword rules)",
    }
