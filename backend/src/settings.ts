import defaults from "../streetwise.config.example.json" with { type: "json" };

export interface ReportType {
  key: string;
  label: string;
}

export interface RoutingRules {
  approval_priority_at_or_above: number;
  approval_confidence_below: number;
  reject_types: string[];
}

export interface TriageSettings {
  model_enabled: boolean;
  model: string;
  model_timeout_ms: number;
  model_retries: number;
}

export interface Settings {
  city: string;
  map: { center: [number, number]; zoom: number; bounds: [[number, number], [number, number]] };
  report_types: ReportType[];
  sizes: string[];
  metrics: Record<string, string>;
  rules: RoutingRules;
  triage: TriageSettings;
}

// JSON imports type arrays as number[], not tuples, hence the double cast.
export const DEFAULT_SETTINGS = defaults as unknown as Settings;

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

// Stored objects are merged over the defaults, so a field added to the defaults later
// (like triage.model) still has a value on a database seeded before it existed.
export function mergeSettings(stored: Record<string, unknown>): Settings {
  const merged: Record<string, unknown> = { ...DEFAULT_SETTINGS };
  for (const [key, value] of Object.entries(stored)) {
    const fallback = merged[key];
    merged[key] = isPlainObject(fallback) && isPlainObject(value) ? { ...fallback, ...value } : value;
  }
  return merged as unknown as Settings;
}

// Each top-level key is one row; a missing or unreadable row falls back to the default.
export async function loadSettings(db: D1Database): Promise<Settings> {
  const { results } = await db.prepare("SELECT key, value FROM settings").all<{ key: string; value: string }>();
  const stored: Record<string, unknown> = {};
  for (const row of results) {
    try {
      stored[row.key] = JSON.parse(row.value);
    } catch {
      console.warn("settings_row_unreadable", { key: row.key });
    }
  }
  return mergeSettings(stored);
}
