export interface TriageRequest {
  id: string;
  text: string;
  lat: number;
  lng: number;
  reported_at: string;
  photo_url: string | null;
}

// What the model or the keyword rules decide about a report.
export interface Decision {
  type: string;
  size: string;
  priority: number;
  confidence: number;
  reason: string;
}

export type Route = "publish" | "needs_approval" | "reject";
export type TriagedBy = "model" | "rules";

// The exact shape of the POST /api/triage response (contract/triage.response.schema.json).
export interface TriageResult extends Decision {
  id: string;
  zone: string;
  route: Route;
  triaged_by: TriagedBy;
}

// The one method of the Workers AI binding we use; narrowed so tests can fake it.
export interface AiRunner {
  run(model: string, input: Record<string, unknown>): Promise<unknown>;
}
