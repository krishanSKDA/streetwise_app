export interface CityStats {
  open: number;
  fixed_30d: number;
  fixed_total: number;
}

const DAY_MS = 24 * 60 * 60 * 1000;

export async function getCityStats(db: D1Database, now: Date): Promise<CityStats> {
  const since = new Date(now.getTime() - 30 * DAY_MS).toISOString();
  const row = await db
    .prepare(
      `SELECT
         SUM(status IN ('published', 'in_progress')) AS open,
         SUM(status = 'fixed' AND fixed_at >= ?1) AS fixed_30d,
         SUM(status = 'fixed') AS fixed_total
       FROM reports`,
    )
    .bind(since)
    .first<CityStats>();
  return {
    open: row?.open ?? 0,
    fixed_30d: row?.fixed_30d ?? 0,
    fixed_total: row?.fixed_total ?? 0,
  };
}
