"""Likely duplicates: an open report close by that says the same thing.

Text similarity is the share of meaningful words two reports have in common (Jaccard).
Distances are planar with longitude scaled by cos(latitude), like geo.py.
"""

import math
import re
from typing import Any

MAX_DISTANCE_M = 150
MIN_SIMILARITY = 0.2
MAX_SUGGESTIONS = 3
EARTH_RADIUS_M = 6_371_000
STOP_WORDS = frozenset(
    "the and near with from this that there for are was has have been very its into onto outside next "
    "road street lane".split()
)


def distance_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    x = math.radians(lng2 - lng1) * math.cos(math.radians((lat1 + lat2) / 2))
    y = math.radians(lat2 - lat1)
    return math.hypot(x, y) * EARTH_RADIUS_M


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"\w+", text.lower()) if len(w) >= 3 and not w.isdigit() and w not in STOP_WORDS}


def similarity(a: str, b: str) -> float:
    words_a, words_b = words(a), words(b)
    if not words_a or not words_b:
        return 0.0
    return len(words_a & words_b) / len(words_a | words_b)


def likely_duplicates(report: dict[str, Any], candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Open reports within 150 m that share enough words, best match first."""
    matches = []
    for other in candidates:
        if other["id"] == report["id"]:
            continue
        distance = distance_m(report["lat"], report["lng"], other["lat"], other["lng"])
        if distance > MAX_DISTANCE_M:
            continue  # the cheap check first
        score = similarity(report["text"], other["text"])
        if score >= MIN_SIMILARITY:
            matches.append({**other, "distance_m": round(distance), "similarity": round(score, 2)})
    matches.sort(key=lambda match: (-match["similarity"], match["distance_m"]))
    return matches[:MAX_SUGGESTIONS]
