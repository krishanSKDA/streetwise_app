import { Hono } from "hono";
import { getCityStats } from "../db/stats.ts";
import { listZones } from "../db/zones.ts";

export const publicRoutes = new Hono<{ Bindings: Env }>();

publicRoutes.get("/zones", async (c) => {
  const zones = await listZones(c.env.DB);
  return c.json({ zones });
});

publicRoutes.get("/stats", async (c) => {
  const stats = await getCityStats(c.env.DB, new Date());
  return c.json(stats);
});
