import { Hono } from "hono";
import { bodyLimit } from "hono/body-limit";
import { listZones } from "../db/zones.ts";
import { rateLimit } from "../lib/rate-limit.ts";
import { loadSettings } from "../settings.ts";
import { triageReport } from "../triage/triage.ts";
import type { AiRunner } from "../triage/types.ts";
import { validateTriageRequest } from "../triage/validate-request.ts";

const MAX_BODY_BYTES = 16 * 1024;

export const triageRoutes = new Hono<{ Bindings: Env }>();

// The contract endpoint: open to the marker, rate limited, never stores anything.
triageRoutes.post(
  "/triage",
  rateLimit("TRIAGE_LIMITER"),
  bodyLimit({
    maxSize: MAX_BODY_BYTES,
    onError: (c) => c.json({ error: "payload_too_large", message: `Body must be at most ${MAX_BODY_BYTES} bytes` }, 413),
  }),
  async (c) => {
    let body: unknown;
    try {
      body = await c.req.json();
    } catch {
      return c.json({ error: "invalid_json", message: "Body must be valid JSON" }, 400);
    }

    const validation = validateTriageRequest(body);
    if (!validation.ok) {
      return c.json({ error: "invalid_request", details: validation.errors }, 400);
    }

    const [settings, zones] = await Promise.all([loadSettings(c.env.DB), listZones(c.env.DB)]);
    const result = await triageReport(validation.value, {
      ai: c.env.AI as unknown as AiRunner,
      settings,
      zones,
    });
    console.log("triage_done", { id: result.id, route: result.route, triaged_by: result.triaged_by });
    return c.json(result);
  },
);
