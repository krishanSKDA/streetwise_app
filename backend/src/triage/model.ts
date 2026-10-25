import { withTimeout } from "../lib/timeout.ts";
import type { ReportType, TriageSettings } from "../settings.ts";
import { parseDecision } from "./parse-decision.ts";
import { buildResponseSchema, buildSystemPrompt, buildUserPrompt } from "./prompt.ts";
import type { AiRunner, Decision } from "./types.ts";

// An attempt with less time than this left is not worth starting.
const MIN_ATTEMPT_MS = 1500;
const MAX_OUTPUT_TOKENS = 200;

export interface ModelCall {
  ai: AiRunner;
  settings: TriageSettings;
  types: ReportType[];
  sizes: string[];
  deadline: number; // epoch ms; every attempt must finish before it
  now?: () => number;
}

function buildInput(text: string, types: ReportType[], sizes: string[]) {
  return {
    messages: [
      { role: "system", content: buildSystemPrompt(types, sizes) },
      { role: "user", content: buildUserPrompt(text) },
    ],
    response_format: { type: "json_schema", json_schema: buildResponseSchema(types, sizes) },
    max_tokens: MAX_OUTPUT_TOKENS,
    temperature: 0,
    // Gemma 4 reasons by default, which costs time and tokens; other models ignore this.
    chat_template_kwargs: { enable_thinking: false },
  };
}

// Tries the model up to 1 + model_retries times inside the deadline. Returns null
// when every attempt failed, timed out or gave invalid output; the caller falls back.
export async function askModel(text: string, call: ModelCall): Promise<Decision | null> {
  const now = call.now ?? Date.now;
  const { model, model_timeout_ms, model_retries } = call.settings;
  const input = buildInput(text, call.types, call.sizes);
  const allowed = { types: call.types.map((t) => t.key), sizes: call.sizes };

  for (let attempt = 1; attempt <= 1 + model_retries; attempt++) {
    const timeLeft = call.deadline - now();
    if (timeLeft < MIN_ATTEMPT_MS) {
      console.warn("model_attempt_skipped", { attempt, timeLeft });
      break;
    }
    const started = now();
    try {
      const output = await withTimeout(call.ai.run(model, input), Math.min(model_timeout_ms, timeLeft));
      const decision = parseDecision(output, allowed);
      console.log("model_attempt", { attempt, model, ms: now() - started, valid: decision !== null });
      if (decision) return decision;
    } catch (error) {
      console.warn("model_attempt_failed", { attempt, model, ms: now() - started, error: String(error) });
    }
  }
  return null;
}
