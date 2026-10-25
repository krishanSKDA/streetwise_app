import type { Decision } from "./types.ts";

const MAX_REASON_LENGTH = 200;

export interface AllowedValues {
  types: string[];
  sizes: string[];
}

// Workers AI models answer in different shapes: { response: object | string } for
// Llama, OpenAI-style { choices: [{ message: { content } }] } for Gemma.
export function extractContent(output: unknown): unknown {
  if (typeof output !== "object" || output === null) return output;
  const record = output as Record<string, unknown>;
  if ("response" in record) return record.response;
  const choices = record.choices as { message?: { content?: unknown } }[] | undefined;
  return choices?.[0]?.message?.content;
}

function toObject(content: unknown): Record<string, unknown> | null {
  if (typeof content === "object" && content !== null) return content as Record<string, unknown>;
  if (typeof content !== "string") return null;
  const start = content.indexOf("{");
  const end = content.lastIndexOf("}");
  if (start === -1 || end <= start) return null;
  try {
    return JSON.parse(content.slice(start, end + 1));
  } catch {
    return null;
  }
}

// Strict: anything outside the allowed values means the model output is not used.
// This is also the defence against prompt injection changing the output shape.
export function parseDecision(output: unknown, allowed: AllowedValues): Decision | null {
  const value = toObject(extractContent(output));
  if (!value) return null;

  const { type, size, priority, confidence, reason } = value;
  if (typeof type !== "string" || !allowed.types.includes(type)) return null;
  if (typeof size !== "string" || !allowed.sizes.includes(size)) return null;
  if (typeof priority !== "number" || !Number.isInteger(priority) || priority < 1 || priority > 5) return null;
  if (typeof confidence !== "number" || !(confidence >= 0 && confidence <= 1)) return null;
  if (typeof reason !== "string" || reason.trim().length === 0) return null;

  return { type, size, priority, confidence, reason: reason.trim().slice(0, MAX_REASON_LENGTH) };
}
