"""Measures triage accuracy on seed/labelled-reports.json.

    uv run python scripts/eval.py --rules                        keyword rules only, no network
    uv run python scripts/eval.py --url http://localhost:8787    the real endpoint (model, with fallback)
    add --label "gemma prompt v4" to name the run in eval/history.md

Every 4th report is held out. Tune on the rest; quote the hold-out numbers honestly.
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND / "src"))

from streetwise.settings import DEFAULT_SETTINGS  # noqa: E402
from streetwise.triage.route import decide_route  # noqa: E402
from streetwise.triage.rules import classify_by_rules  # noqa: E402

REQUEST_TIMEOUT_SECONDS = 12


def is_hold_out(index: int) -> bool:
    return index % 4 == 3


def via_endpoint(report: dict, base_url: str) -> dict:
    body = {key: value for key, value in report.items() if key != "expected"}
    request = urllib.request.Request(
        f"{base_url}/api/triage", data=json.dumps(body).encode(), method="POST",
        # Cloudflare refuses urllib's default "Python-urllib" user agent on workers.dev (error 1010).
        headers={"Content-Type": "application/json", "User-Agent": "streetwise-eval/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise SystemExit(f"{report['id']}: HTTP {error.code} {error.read().decode()}") from None


def via_rules(report: dict) -> dict:
    decision = classify_by_rules(report["text"])
    route = decide_route(decision, DEFAULT_SETTINGS["rules"])
    return {**decision, "zone": report["expected"]["zone"], "route": route, "triaged_by": "rules"}


def triage_all(reports: list[dict], base_url: str | None) -> list[dict]:
    outcomes = []
    for report in reports:
        started = time.monotonic()
        result = via_endpoint(report, base_url) if base_url else via_rules(report)
        outcomes.append({"report": report, "result": result, "seconds": time.monotonic() - started})
        print(".", end="", flush=True)
    print()
    return outcomes


def percent(part: int, whole: int) -> str:
    return "-" if whole == 0 else f"{round(100 * part / whole)}% ({part}/{whole})"


def summarise(name: str, outcomes: list[dict]) -> dict[str, str]:
    def count(test) -> int:
        return sum(1 for o in outcomes if test(o["result"], o["report"]["expected"]))

    threshold = DEFAULT_SETTINGS["rules"]["approval_priority_at_or_above"]
    urgent = [o for o in outcomes if o["report"]["expected"]["priority"] >= threshold]
    n = len(outcomes)
    return {
        "set": name,
        "type": percent(count(lambda r, e: r["type"] == e["type"]), n),
        "priority": percent(count(lambda r, e: r["priority"] == e["priority"]), n),
        "priority ±1": percent(count(lambda r, e: abs(r["priority"] - e["priority"]) <= 1), n),
        "size": percent(count(lambda r, e: r["size"] == e["size"]), n),
        "zone": percent(count(lambda r, e: r["zone"] == e["zone"]), n),
        "urgent published": f"{sum(1 for o in urgent if o['result']['route'] == 'publish')} of {len(urgent)}",
    }


def print_table(rows: list[dict[str, str]]) -> None:
    columns = list(rows[0])
    widths = {c: max(len(c), *(len(row[c]) for row in rows)) for c in columns}
    print("  ".join(c.ljust(widths[c]) for c in columns))
    for row in rows:
        print("  ".join(row[c].ljust(widths[c]) for c in columns))


def print_misses(outcomes: list[dict]) -> None:
    misses = [o for o in outcomes if (o["result"]["type"], o["result"]["priority"])
              != (o["report"]["expected"]["type"], o["report"]["expected"]["priority"])]
    print(f"\nMisses ({len(misses)}):")
    for o in misses:
        report, result, expected = o["report"], o["result"], o["report"]["expected"]
        print(f"  {report['id']} expected {expected['type']}/P{expected['priority']}, "
              f"got {result['type']}/P{result['priority']} (conf {result['confidence']}, {result['triaged_by']}) "
              f"\"{report['text']}\" -> {result['reason']}")


def record_run(label: str, rows: list[dict[str, str]], outcomes: list[dict]) -> None:
    folder = BACKEND / "eval"
    folder.mkdir(exist_ok=True)
    stamp = datetime.now(UTC).isoformat(timespec="minutes")
    (folder / "last-run.json").write_text(json.dumps({"label": label, "stamp": stamp, "rows": rows,
                                                      "outcomes": outcomes}, indent=2), encoding="utf-8")
    everything, _, hold_out = rows
    with (folder / "history.md").open("a", encoding="utf-8") as history:
        history.write(f"| {stamp[:16]} | {label} | {everything['type']} | {everything['priority']} | "
                      f"{hold_out['type']} | {hold_out['priority']} | {everything['urgent published']} |\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Triage accuracy on the 40 labelled reports")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--rules", action="store_true", help="keyword rules only, no network")
    mode.add_argument("--url", help="base URL of a running Streetwise, e.g. http://localhost:8787")
    parser.add_argument("--label", help="name of this run in eval/history.md")
    args = parser.parse_args()

    reports = json.loads((BACKEND / "seed/labelled-reports.json").read_text(encoding="utf-8"))["reports"]
    outcomes = triage_all(reports, args.url)
    rows = [
        summarise("all 40", outcomes),
        summarise("tune 30", [o for i, o in enumerate(outcomes) if not is_hold_out(i)]),
        summarise("hold-out 10", [o for i, o in enumerate(outcomes) if is_hold_out(i)]),
    ]
    print_table(rows)
    fell_back = sum(1 for o in outcomes if o["result"]["triaged_by"] == "rules")
    slowest = max(o["seconds"] for o in outcomes)
    print(f"Triaged by rules: {fell_back}/{len(outcomes)}. Slowest: {slowest:.1f} s.")
    print_misses(outcomes)
    record_run(args.label or ("rules only" if args.rules else args.url), rows, outcomes)


if __name__ == "__main__":
    main()
