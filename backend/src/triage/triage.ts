import { findZone, type ZoneShape } from "../geo/zones.ts";
import type { Settings } from "../settings.ts";
import { askModel } from "./model.ts";
import { decideRoute } from "./route.ts";
import { classifyByRules } from "./rules.ts";
import type { AiRunner, Decision, TriageRequest, TriageResult, TriagedBy } from "./types.ts";

// The contract allows 10 s. Model attempts must finish inside this budget, leaving
// room for the rules fallback, the database reads and the network.
export const TRIAGE_BUDGET_MS = 8500;

export interface TriageContext {
  ai: AiRunner;
  settings: Settings;
  zones: ZoneShape[];
  now?: () => number;
}

async function decide(text: string, ctx: TriageContext): Promise<{ decision: Decision; by: TriagedBy }> {
  const { settings } = ctx;
  if (settings.triage.model_enabled) {
    const now = ctx.now ?? Date.now;
    const decision = await askModel(text, {
      ai: ctx.ai,
      settings: settings.triage,
      types: settings.report_types,
      sizes: settings.sizes,
      deadline: now() + TRIAGE_BUDGET_MS,
      now,
    });
    if (decision) return { decision, by: "model" };
    console.warn("triage_fallback_to_rules", { reason: "model_unavailable_or_invalid" });
  }
  return { decision: classifyByRules(text), by: "rules" };
}

export async function triageReport(request: TriageRequest, ctx: TriageContext): Promise<TriageResult> {
  const zone = findZone(request.lat, request.lng, ctx.zones);
  const { decision, by } = await decide(request.text, ctx);
  return {
    id: request.id,
    type: decision.type,
    size: decision.size,
    priority: decision.priority,
    zone: zone.id,
    confidence: decision.confidence,
    reason: decision.reason,
    route: decideRoute(decision, ctx.settings.rules),
    triaged_by: by,
  };
}
