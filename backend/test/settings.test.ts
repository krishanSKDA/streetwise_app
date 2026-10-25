import { describe, expect, it } from "vitest";
import { DEFAULT_SETTINGS, mergeSettings } from "../src/settings.ts";

describe("mergeSettings", () => {
  it("returns the defaults when nothing is stored", () => {
    expect(mergeSettings({})).toEqual(DEFAULT_SETTINGS);
  });

  it("keeps defaults for fields a stored object does not have yet", () => {
    const merged = mergeSettings({ triage: { model_timeout_ms: 5000, model_retries: 0 } });
    expect(merged.triage).toEqual({ ...DEFAULT_SETTINGS.triage, model_timeout_ms: 5000, model_retries: 0 });
  });

  it("replaces arrays and plain values as a whole", () => {
    const merged = mergeSettings({ sizes: ["s", "l"], city: "Kandy" });
    expect(merged.sizes).toEqual(["s", "l"]);
    expect(merged.city).toBe("Kandy");
  });
});
