import { describe, expect, it } from "vitest";
import { classifyByRules } from "../src/triage/rules.ts";

describe("classifyByRules", () => {
  it("classifies each maintenance type from keywords", () => {
    expect(classifyByRules("Big pothole on the main road").type).toBe("pothole");
    expect(classifyByRules("Street light out on our lane").type).toBe("street_light");
    expect(classifyByRules("Flood water on the road after the rain").type).toBe("flooding");
    expect(classifyByRules("Garbage bags dumped by the wall").type).toBe("rubbish");
  });

  it("understands common Sinhala and Tamil words in English letters", () => {
    expect(classifyByRules("Wathura full on the road").type).toBe("flooding");
    expect(classifyByRules("Kunu godak lane eke").type).toBe("rubbish");
  });

  it("lets a strong keyword win over a weak one", () => {
    expect(classifyByRules("Pothole filled with water outside the hospital").type).toBe("pothole");
  });

  it("marks text with no maintenance keywords as not relevant, priority 1", () => {
    const decision = classifyByRules("Can you tell me the bus timetable to Kandy?");
    expect(decision).toMatchObject({ type: "not_relevant", priority: 1 });
  });

  it("gives danger words priority 5 and hazards near people priority 4", () => {
    expect(classifyByRules("Live wire sparking from the lamp post").priority).toBe(5);
    expect(classifyByRules("Pothole near the school gate").priority).toBe(4);
  });

  it("gives cosmetic or still-working problems priority 1", () => {
    expect(classifyByRules("Light flickering at the corner but still on").priority).toBe(1);
  });

  it("keeps confidence modest so unclear keyword decisions reach a person", () => {
    for (const text of ["pothole", "water", "Garbage bags dumped by the wall, rubbish everywhere, rats"]) {
      const { confidence } = classifyByRules(text);
      expect(confidence).toBeGreaterThan(0);
      expect(confidence).toBeLessThanOrEqual(0.75);
    }
  });

  it("always returns a reason that says the rules decided", () => {
    expect(classifyByRules("Test test 123").reason).toMatch(/keyword rules/);
    expect(classifyByRules("Pothole").reason).toMatch(/keyword rules/);
  });
});
