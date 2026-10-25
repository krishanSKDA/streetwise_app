// Measures triage accuracy on seed/labelled-reports.json.
//
//   node scripts/eval.ts --rules                       keyword rules only, no network
//   node scripts/eval.ts --url http://localhost:8787   the real endpoint (model, with fallback)
//   add --label "gemma prompt v2" to name the run in eval/history.md
//
// Every 4th report is held out. Tune on the rest; quote the hold-out numbers honestly.

import { appendFileSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { parseArgs } from "node:util";
import { DEFAULT_SETTINGS } from "../src/settings.ts";
import { decideRoute } from "../src/triage/route.ts";
import { classifyByRules } from "../src/triage/rules.ts";
import type { TriageResult } from "../src/triage/types.ts";

interface Labelled {
  id: string;
  text: string;
  lat: number;
  lng: number;
  reported_at: string;
  photo_url: string | null;
  expected: { type: string; size: string; priority: number; zone: string };
}

interface Outcome {
  report: Labelled;
  result: Pick<TriageResult, "type" | "size" | "priority" | "zone" | "route" | "triaged_by" | "reason" | "confidence">;
  ms: number;
}

const REQUEST_TIMEOUT_MS = 12_000;
const { values: args } = parseArgs({
  options: { url: { type: "string" }, rules: { type: "boolean" }, label: { type: "string" } },
});

function isHoldOut(index: number): boolean {
  return index % 4 === 3;
}

async function viaEndpoint(report: Labelled, baseUrl: string): Promise<Outcome["result"]> {
  const { expected: _answers, ...body } = report;
  const res = await fetch(`${baseUrl}/api/triage`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}: ${await res.text()}`);
  return res.json();
}

function viaRules(report: Labelled): Outcome["result"] {
  const decision = classifyByRules(report.text);
  const route = decideRoute(decision, DEFAULT_SETTINGS.rules);
  return { ...decision, zone: report.expected.zone, route, triaged_by: "rules" };
}

async function triageAll(reports: Labelled[]): Promise<Outcome[]> {
  const outcomes: Outcome[] = [];
  for (const report of reports) {
    const started = Date.now();
    const result = args.url ? await viaEndpoint(report, args.url) : viaRules(report);
    outcomes.push({ report, result, ms: Date.now() - started });
    process.stdout.write(".");
  }
  process.stdout.write("\n");
  return outcomes;
}

function percent(part: number, whole: number): string {
  return whole === 0 ? "-" : `${Math.round((100 * part) / whole)}% (${part}/${whole})`;
}

function summarise(name: string, outcomes: Outcome[]) {
  const count = (test: (o: Outcome) => boolean) => outcomes.filter(test).length;
  const n = outcomes.length;
  const urgent = outcomes.filter((o) => o.report.expected.priority >= DEFAULT_SETTINGS.rules.approval_priority_at_or_above);
  return {
    set: name,
    type: percent(count((o) => o.result.type === o.report.expected.type), n),
    priority: percent(count((o) => o.result.priority === o.report.expected.priority), n),
    "priority ±1": percent(count((o) => Math.abs(o.result.priority - o.report.expected.priority) <= 1), n),
    size: percent(count((o) => o.result.size === o.report.expected.size), n),
    zone: percent(count((o) => o.result.zone === o.report.expected.zone), n),
    "urgent published": `${urgent.filter((o) => o.result.route === "publish").length} of ${urgent.length}`,
  };
}

function printMisses(outcomes: Outcome[]) {
  const misses = outcomes.filter(
    (o) => o.result.type !== o.report.expected.type || o.result.priority !== o.report.expected.priority,
  );
  console.log(`\nMisses (${misses.length}):`);
  for (const { report, result } of misses) {
    const e = report.expected;
    console.log(
      `  ${report.id} expected ${e.type}/P${e.priority}, got ${result.type}/P${result.priority} ` +
        `(conf ${result.confidence}, ${result.triaged_by}) "${report.text}" -> ${result.reason}`,
    );
  }
}

function recordRun(label: string, rows: ReturnType<typeof summarise>[], outcomes: Outcome[]) {
  mkdirSync("eval", { recursive: true });
  const stamp = new Date().toISOString();
  writeFileSync(`eval/last-run.json`, JSON.stringify({ label, stamp, rows, outcomes }, null, 2));
  const [all, , holdOut] = rows;
  appendFileSync(
    "eval/history.md",
    `| ${stamp.slice(0, 16)} | ${label} | ${all.type} | ${all.priority} | ${holdOut.type} | ${holdOut.priority} | ${all["urgent published"]} |\n`,
  );
}

async function main() {
  if (!args.url && !args.rules) throw new Error("Pass --rules or --url <base url>");
  const { reports } = JSON.parse(readFileSync("seed/labelled-reports.json", "utf8")) as { reports: Labelled[] };
  const outcomes = await triageAll(reports);

  const rows = [
    summarise("all 40", outcomes),
    summarise("tune 30", outcomes.filter((_, i) => !isHoldOut(i))),
    summarise("hold-out 10", outcomes.filter((_, i) => isHoldOut(i))),
  ];
  console.table(rows);

  const fellBack = outcomes.filter((o) => o.result.triaged_by === "rules").length;
  const slowest = Math.max(...outcomes.map((o) => o.ms));
  console.log(`Triaged by rules: ${fellBack}/${outcomes.length}. Slowest: ${slowest} ms.`);
  printMisses(outcomes);

  recordRun(args.label ?? (args.rules ? "rules only" : args.url!), rows, outcomes);
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
