import type { CityConfig, DecidedBy, Status, Zone } from "../types";

export type Role = "staff" | "admin";
export type QueueReason = "high_priority" | "low_confidence" | "not_relevant" | "possible_duplicate";

export interface StaffUser {
  id: number;
  email: string;
  role: Role;
}

export interface QueueItem {
  id: string;
  text: string;
  lat: number;
  lng: number;
  type: string;
  size: string | null;
  priority: number;
  zone: string;
  confidence: number | null;
  reason: string | null;
  status: Status;
  created_at: string;
  has_photo: boolean;
  is_example: boolean;
  reasons: QueueReason[];
  duplicate_of: string[];
}

export interface Queue {
  items: QueueItem[];
  counts: Record<QueueReason, number>;
}

export interface Duplicate {
  id: string;
  text: string;
  lat: number;
  lng: number;
  type: string;
  priority: number;
  status: Status;
  created_at: string;
  distance_m: number;
  similarity: number;
}

export interface ReportEvent {
  actor_type: "citizen" | "system" | "person";
  actor: string | null;
  action: string;
  field: string | null;
  old_value: string | null;
  new_value: string | null;
  note: string | null;
  created_at: string;
}

export interface ReportDetail {
  report: {
    id: string;
    text: string;
    lat: number;
    lng: number;
    type: string;
    size: string | null;
    priority: number;
    zone_id: string;
    confidence: number | null;
    reason: string | null;
    route: string | null;
    triaged_by: "model" | "rules" | null;
    status: Status;
    merged_into: string | null;
    created_at: string;
    updated_at: string;
    fixed_at: string | null;
    reviewed_at: string | null;
    has_photo: boolean;
    is_example: boolean;
    decided_by: DecidedBy;
  };
  zone: Omit<Zone, "polygon"> | null;
  reasons: QueueReason[];
  duplicates: Duplicate[];
  merged_reports: string[];
  events: ReportEvent[];
}

export interface AdminZone extends Omit<Zone, "polygon"> {
  open: number;
  needs_review: number;
}

export interface Settings extends CityConfig {
  rules: { approval_priority_at_or_above: number; approval_confidence_below: number; reject_types: string[] };
  triage: { model_enabled: boolean; model: string; model_timeout_ms: number; model_retries: number };
}

export interface Account {
  id: number;
  email: string;
  role: Role;
  active: boolean;
  created_at: string;
}

export interface AuditEntry extends ReportEvent {
  seq: number;
  target_type: "report" | "zone" | "settings" | "user";
  target_id: string;
}
