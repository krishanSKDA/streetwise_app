import type { DecidedBy, Status } from "./types";

export const PRIORITY_NAMES: Record<number, string> = {
  5: "Danger now",
  4: "Urgent",
  3: "This week",
  2: "Minor",
  1: "Low",
};

export const STATUS_NAMES: Record<Status, string> = {
  received: "Received",
  needs_review: "Being checked",
  published: "Open",
  in_progress: "In progress",
  fixed: "Fixed",
  rejected: "Not taken forward",
  merged: "Merged",
};

export const DECIDED_BY_NAMES: Record<DecidedBy, string> = {
  model: "Sorted by AI",
  rules: "Sorted by keyword rules",
  person: "Checked by staff",
  example: "Example data",
};

export function typeLabels(types: { key: string; label: string }[]): Record<string, string> {
  return Object.fromEntries(types.map((t) => [t.key, t.label]));
}

const DATE = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const DAY = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });

export function formatDateTime(iso: string): string {
  return DATE.format(new Date(iso));
}

export function formatDay(isoDate: string): string {
  return DAY.format(new Date(isoDate));
}

export function timeAgo(iso: string, now = Date.now()): string {
  const minutes = Math.round((now - new Date(iso).getTime()) / 60000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} h ago`;
  const days = Math.round(hours / 24);
  return `${days} d ago`;
}
