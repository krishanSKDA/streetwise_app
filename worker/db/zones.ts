export interface Zone {
  id: string;
  name: string;
  crew: string;
  polygon: [number, number][];
  status: "active" | "paused";
  pause_reason: string | null;
  paused_until: string | null;
}

type ZoneRow = Omit<Zone, "polygon"> & { polygon: string };

export async function listZones(db: D1Database): Promise<Zone[]> {
  const { results } = await db
    .prepare("SELECT id, name, crew, polygon, status, pause_reason, paused_until FROM zones ORDER BY id")
    .all<ZoneRow>();
  return results.map((row) => ({ ...row, polygon: JSON.parse(row.polygon) }));
}
