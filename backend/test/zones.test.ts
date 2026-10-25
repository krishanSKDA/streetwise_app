import { describe, expect, it } from "vitest";
import { findZone, isPointInPolygon, type Point } from "../src/geo/zones.ts";
import seed from "../seed/zones.json" with { type: "json" };

const zones = seed.zones.map((z) => ({ id: z.id, polygon: z.polygon as Point[] }));

describe("findZone", () => {
  it("finds the zone a point falls inside", () => {
    expect(findZone(6.9147, 79.873, zones).id).toBe("Z-03"); // contract example, Borella
    expect(findZone(6.935, 79.85, zones).id).toBe("Z-01");
  });

  it("picks the nearest zone for a point in a gap between zones", () => {
    // Between Z-02 (east edge 79.862) and Z-03 (west edge 79.868), closer to Z-02.
    expect(findZone(6.915, 79.863, zones).id).toBe("Z-02");
    expect(findZone(6.915, 79.867, zones).id).toBe("Z-03");
  });

  it("picks the nearest zone for a point outside the city", () => {
    expect(findZone(6.95, 79.85, zones).id).toBe("Z-01"); // north of Fort
    expect(findZone(6.85, 79.86, zones).id).toBe("Z-04"); // south of Wellawatte
  });

  it("puts every labelled report in its labelled zone", async () => {
    const { reports } = (await import("../seed/labelled-reports.json", { with: { type: "json" } })).default;
    for (const report of reports) {
      expect(findZone(report.lat, report.lng, zones).id, report.id).toBe(report.expected.zone);
    }
  });
});

describe("isPointInPolygon", () => {
  const square: Point[] = [[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]];

  it("tells inside from outside", () => {
    expect(isPointInPolygon([0.5, 0.5], square)).toBe(true);
    expect(isPointInPolygon([1.5, 0.5], square)).toBe(false);
  });
});
