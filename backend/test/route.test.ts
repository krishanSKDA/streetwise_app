import { describe, expect, it } from "vitest";
import { decideRoute } from "../src/triage/route.ts";
import type { Decision } from "../src/triage/types.ts";

const rules = { approval_priority_at_or_above: 4, approval_confidence_below: 0.7, reject_types: ["not_relevant"] };

function decision(overrides: Partial<Decision>): Decision {
  return { type: "pothole", size: "medium", priority: 3, confidence: 0.9, reason: "test", ...overrides };
}

describe("decideRoute", () => {
  it("publishes a confident, ordinary report", () => {
    expect(decideRoute(decision({}), rules)).toBe("publish");
  });

  it("sends priority 4 and 5 to a person", () => {
    expect(decideRoute(decision({ priority: 4 }), rules)).toBe("needs_approval");
    expect(decideRoute(decision({ priority: 5 }), rules)).toBe("needs_approval");
  });

  it("sends confidence under the threshold to a person, and publishes exactly at it", () => {
    expect(decideRoute(decision({ confidence: 0.69 }), rules)).toBe("needs_approval");
    expect(decideRoute(decision({ confidence: 0.7 }), rules)).toBe("publish");
  });

  it("rejects not_relevant", () => {
    expect(decideRoute(decision({ type: "not_relevant", priority: 1 }), rules)).toBe("reject");
  });

  it("rejects not_relevant even at high priority and low confidence (precedence)", () => {
    expect(decideRoute(decision({ type: "not_relevant", priority: 5, confidence: 0.1 }), rules)).toBe("reject");
  });

  it("reads the thresholds from settings, not constants", () => {
    const strict = { ...rules, approval_priority_at_or_above: 3, approval_confidence_below: 0.95 };
    expect(decideRoute(decision({ priority: 3 }), strict)).toBe("needs_approval");
    expect(decideRoute(decision({ priority: 2, confidence: 0.9 }), strict)).toBe("needs_approval");
  });
});
