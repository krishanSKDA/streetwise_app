"""The facts a weekly summary may use, computed from the database.

The model sees only these facts: counts, types, zones and priorities, never a citizen's own
words. Each fact has a key; a sentence cites keys, and the server turns them into the
report ids behind them, so a sentence can only link to reports the facts really contain.
"""

from dataclasses import dataclass, field
from typing import Any

URGENT_PRIORITY = 4
MAX_URGENT = 5


@dataclass
class Facts:
    first_day: str
    last_day: str
    items: list[dict[str, Any]] = field(default_factory=list)  # what the model sees
    report_ids: dict[str, list[str]] = field(default_factory=dict)  # fact key -> report ids

    def add(self, key: str, ids: list[str], **data: Any) -> None:
        self.items.append({"key": key, **data})
        self.report_ids[key] = ids


def _grouped(rows: list[dict[str, Any]], column: str) -> list[tuple[str, list[str]]]:
    groups: dict[str, list[str]] = {}
    for row in rows:
        groups.setdefault(row[column], []).append(row["id"])
    return sorted(groups.items(), key=lambda group: (-len(group[1]), group[0]))


def build_facts(reported: list[dict[str, Any]], fixed: list[dict[str, Any]], type_labels: dict[str, str],
                zone_names: dict[str, str], first_day: str, last_day: str) -> Facts:
    """reported: public reports received in the week; fixed: reports fixed in the week."""
    facts = Facts(first_day, last_day)
    if reported:
        facts.add("reported", [r["id"] for r in reported], says="reports received and shown publicly", count=len(reported))
    if fixed:
        facts.add("fixed", [r["id"] for r in fixed], says="reports fixed", count=len(fixed))
    for kind, ids in _grouped(reported, "type"):
        facts.add(f"type:{kind}", ids, says="reports of this type", type=type_labels.get(kind, kind), count=len(ids))
    for zone, ids in _grouped(reported, "zone"):
        facts.add(f"zone:{zone}", ids, says="reports in this zone", zone=zone_names.get(zone, zone), count=len(ids))
    urgent = sorted((r for r in reported if r["priority"] >= URGENT_PRIORITY and r["status"] != "fixed"),
                    key=lambda r: (-r["priority"], r["created_at"]))
    if urgent:
        # The true total, so "how many are urgent" never comes from counting the examples below.
        facts.add("urgent", [r["id"] for r in urgent], says="urgent reports still open", count=len(urgent))
    for report in urgent[:MAX_URGENT]:
        facts.add(f"urgent:{report['id']}", [report["id"]], says="one of the most urgent reports still open",
                  type=type_labels.get(report["type"], report["type"]),
                  zone=zone_names.get(report["zone"], report["zone"]), priority=report["priority"])
    return facts


def numbers_in(fact: dict[str, Any]) -> set[str]:
    """The numbers a sentence citing this fact may write."""
    return {str(value) for value in fact.values() if isinstance(value, int) and not isinstance(value, bool)}
