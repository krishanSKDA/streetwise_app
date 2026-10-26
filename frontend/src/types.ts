export type Status = "published" | "in_progress" | "fixed" | "needs_review" | "rejected" | "merged" | "received";
export type DecidedBy = "model" | "rules" | "person" | "example";

export interface PublicReport {
  id: string;
  text: string;
  lat: number;
  lng: number;
  type: string;
  size: string | null;
  priority: number;
  zone: string;
  status: Status;
  created_at: string;
  fixed_at: string | null;
  has_photo: boolean;
  is_example: boolean;
  decided_by: DecidedBy;
  voices: number; // 1 + the reports merged into this one
}

export interface Zone {
  id: string;
  name: string;
  crew: string;
  polygon: [number, number][];
  status: "active" | "paused";
  pause_reason: string | null;
  paused_until: string | null;
}

export type ZoneSummary = Pick<Zone, "id" | "name" | "status" | "pause_reason" | "paused_until">;

export interface CityConfig {
  city: string;
  map: { center: [number, number]; zoom: number; bounds: [[number, number], [number, number]] };
  report_types: { key: string; label: string }[];
  sizes: string[];
  metrics: { open: string; fixed_30d: string; fixed_total: string };
}

export interface Stats {
  open: number;
  fixed_30d: number;
  fixed_total: number;
}

export interface DailyCount {
  date: string; // YYYY-MM-DD, a UTC day
  reported: number;
  fixed: number;
}

export interface ZoneForecast {
  id: string;
  name: string;
  expected: number; // reports expected in the next 7 days
  last_week: { predicted: number; actual: number; error: number };
}

export interface Forecast {
  from: string;
  to: string;
  zones: ZoneForecast[];
}

export interface WeeklySummaryData {
  from: string;
  to: string;
  written_by: "model" | "rules";
  sentences: { text: string; report_ids: string[] }[];
}

export interface CreatedReport {
  id: string;
  follow_url: string;
  status: Status;
  zone: ZoneSummary;
  received_at: string;
}

export interface TimelineStep {
  step: string;
  title: string;
  detail: string;
  at: string;
}

export interface FollowData {
  id: string;
  text: string;
  status: Status;
  type: string;
  priority: number;
  created_at: string;
  zone: ZoneSummary | null;
  has_photo: boolean;
  merged_into: { id: string; status: Status } | null;
  timeline: TimelineStep[];
}
