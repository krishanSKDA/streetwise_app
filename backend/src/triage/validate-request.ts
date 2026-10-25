import type { TriageRequest } from "./types.ts";

export type Validation<T> = { ok: true; value: T } | { ok: false; errors: string[] };

const MAX_ID_LENGTH = 40;
const MAX_TEXT_LENGTH = 2000;
const MAX_URL_LENGTH = 2048;

// ISO 8601 with an offset. Seconds are optional: the labelled data has "2026-10-22T19:04+05:30".
const DATE_TIME = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,9})?)?(Z|[+-]\d{2}:\d{2})$/;

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isNumberInRange(value: unknown, min: number, max: number): value is number {
  return typeof value === "number" && Number.isFinite(value) && value >= min && value <= max;
}

export function isDateTime(value: unknown): value is string {
  return typeof value === "string" && DATE_TIME.test(value) && !Number.isNaN(Date.parse(value));
}

function isHttpUrl(value: string): boolean {
  if (value.length > MAX_URL_LENGTH) return false;
  try {
    const { protocol } = new URL(value);
    return protocol === "https:" || protocol === "http:";
  } catch {
    return false;
  }
}

function checkId(id: unknown): string | null {
  if (typeof id !== "string" || id.length === 0 || id.length > MAX_ID_LENGTH) {
    return `id must be a string of 1 to ${MAX_ID_LENGTH} characters`;
  }
  return null;
}

function checkText(text: unknown): string | null {
  if (typeof text !== "string" || text.trim().length === 0 || text.length > MAX_TEXT_LENGTH) {
    return `text must be a non-empty string of at most ${MAX_TEXT_LENGTH} characters`;
  }
  return null;
}

function checkPhotoUrl(photoUrl: unknown): string | null {
  if (photoUrl === undefined || photoUrl === null) return null;
  if (typeof photoUrl !== "string" || !isHttpUrl(photoUrl)) return "photo_url must be null or an http(s) URL";
  return null;
}

// Unknown extra fields are ignored rather than rejected, so a marker that sends one
// more field still gets a decision. Everything the contract names is checked.
export function validateTriageRequest(body: unknown): Validation<TriageRequest> {
  if (!isObject(body)) return { ok: false, errors: ["body must be a JSON object"] };

  const errors = [
    checkId(body.id),
    checkText(body.text),
    isNumberInRange(body.lat, -90, 90) ? null : "lat must be a number from -90 to 90",
    isNumberInRange(body.lng, -180, 180) ? null : "lng must be a number from -180 to 180",
    isDateTime(body.reported_at) ? null : "reported_at must be an ISO 8601 date-time with an offset",
    checkPhotoUrl(body.photo_url),
  ].filter((error): error is string => error !== null);

  if (errors.length > 0) return { ok: false, errors };

  return {
    ok: true,
    value: {
      id: body.id as string,
      text: (body.text as string).trim(),
      lat: body.lat as number,
      lng: body.lng as number,
      reported_at: body.reported_at as string,
      photo_url: (body.photo_url as string | null | undefined) ?? null,
    },
  };
}
