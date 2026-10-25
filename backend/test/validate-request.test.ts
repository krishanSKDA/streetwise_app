import { describe, expect, it } from "vitest";
import { validateTriageRequest } from "../src/triage/validate-request.ts";

const valid = {
  id: "r-0412",
  text: "Deep pothole by the bus stop, a scooter nearly fell",
  lat: 6.9147,
  lng: 79.873,
  reported_at: "2026-10-27T08:14:00+05:30",
  photo_url: null,
};

function errorsFor(body: unknown): string[] {
  const result = validateTriageRequest(body);
  return result.ok ? [] : result.errors;
}

describe("validateTriageRequest", () => {
  it("accepts the contract example", () => {
    expect(validateTriageRequest(valid)).toEqual({ ok: true, value: valid });
  });

  it("accepts a date-time without seconds, as in the labelled data", () => {
    expect(errorsFor({ ...valid, reported_at: "2026-10-22T19:04+05:30" })).toEqual([]);
  });

  it("accepts UTC and fractional seconds", () => {
    expect(errorsFor({ ...valid, reported_at: "2026-10-22T13:34:00.123Z" })).toEqual([]);
  });

  it("treats a missing photo_url as null and ignores unknown fields", () => {
    const { photo_url: _omitted, ...withoutPhoto } = valid;
    const result = validateTriageRequest({ ...withoutPhoto, extra: "ignored" });
    expect(result).toEqual({ ok: true, value: { ...valid, photo_url: null } });
  });

  it("rejects bodies that are not objects", () => {
    for (const body of [null, "text", 42, [valid]]) {
      expect(errorsFor(body)).toEqual(["body must be a JSON object"]);
    }
  });

  it("reports every missing required field", () => {
    expect(errorsFor({})).toHaveLength(5);
  });

  it("rejects wrong types and out-of-range values", () => {
    expect(errorsFor({ ...valid, id: 42 })).toHaveLength(1);
    expect(errorsFor({ ...valid, id: "x".repeat(41) })).toHaveLength(1);
    expect(errorsFor({ ...valid, text: "   " })).toHaveLength(1);
    expect(errorsFor({ ...valid, text: "x".repeat(2001) })).toHaveLength(1);
    expect(errorsFor({ ...valid, lat: 91 })).toHaveLength(1);
    expect(errorsFor({ ...valid, lng: "79.8" })).toHaveLength(1);
    expect(errorsFor({ ...valid, lat: Number.NaN })).toHaveLength(1);
  });

  it("rejects dates without an offset or that do not exist", () => {
    expect(errorsFor({ ...valid, reported_at: "2026-10-27T08:14:00" })).toHaveLength(1);
    expect(errorsFor({ ...valid, reported_at: "yesterday" })).toHaveLength(1);
    expect(errorsFor({ ...valid, reported_at: "2026-13-45T08:14+05:30" })).toHaveLength(1);
  });

  it("accepts http(s) photo URLs only", () => {
    expect(errorsFor({ ...valid, photo_url: "https://example.com/p.jpg" })).toEqual([]);
    expect(errorsFor({ ...valid, photo_url: "javascript:alert(1)" })).toHaveLength(1);
    expect(errorsFor({ ...valid, photo_url: "not a url" })).toHaveLength(1);
  });
});
