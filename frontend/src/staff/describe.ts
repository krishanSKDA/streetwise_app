// Plain words for report history and audit log entries.

import { STATUS_NAMES } from "../format";
import type { Status } from "../types";
import type { QueueReason, ReportEvent } from "./types";

export const REASON_NAMES: Record<QueueReason, string> = {
  high_priority: "High priority",
  low_confidence: "Low confidence",
  not_relevant: "Not relevant",
  possible_duplicate: "Possible duplicate",
};

const TRIAGED_BY: Record<string, string> = { model: "the AI", rules: "keyword rules" };

type Labels = Record<string, string>;

export function who(event: Pick<ReportEvent, "actor_type" | "actor">): string {
  if (event.actor) return event.actor;
  return event.actor_type === "citizen" ? "Citizen" : "Streetwise";
}

function statusName(value: string | null): string {
  return value ? (STATUS_NAMES[value as Status] ?? value) : "nothing";
}

function parse(value: string | null): Record<string, unknown> {
  try {
    return value ? JSON.parse(value) : {};
  } catch {
    return {};
  }
}

function describeZone(event: ReportEvent): string {
  const zone = parse(event.new_value);
  return zone.status === "paused" ? `Paused: ${zone.pause_reason}, until ${zone.paused_until}` : "Made active again";
}

function describeAccount(event: ReportEvent): string {
  const before = parse(event.old_value);
  const after = parse(event.new_value);
  const changes = [];
  if (after.role !== before.role) changes.push(`role ${before.role} → ${after.role}`);
  if (after.active !== before.active) changes.push(after.active ? "access restored" : "access removed");
  if (after.password) changes.push("new password set");
  return `Account changed: ${changes.join(", ")}`;
}

export function describe(event: ReportEvent, labels: Labels): string {
  const label = (key: string | null) => (key ? (labels[key] ?? key) : "nothing");
  switch (event.action) {
    case "received":
      return "Report received";
    case "triaged": {
      const triage = parse(event.new_value);
      return `Sorted as ${label(String(triage.type))}, priority ${triage.priority}, by ${TRIAGED_BY[String(triage.triaged_by)] ?? triage.triaged_by}`;
    }
    case "status":
      return `${statusName(event.old_value)} → ${statusName(event.new_value)}${event.note ? `: ${event.note}` : ""}`;
    case "edited": {
      const show = event.field === "type" ? label : (value: string | null) => value ?? "nothing";
      const field = event.field ? event.field[0].toUpperCase() + event.field.slice(1) : "A field";
      return `${field} changed from ${show(event.old_value)} to ${show(event.new_value)}`;
    }
    case "reviewed":
      return event.note ?? "Checked";
    case "zone_changed":
      return describeZone(event);
    case "setting_changed":
      return "Setting changed";
    case "user_added": {
      const account = parse(event.new_value);
      return `Added ${account.email} as ${account.role}`;
    }
    case "user_changed":
      return describeAccount(event);
    default:
      return event.action;
  }
}
