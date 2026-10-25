import { useEffect, useState } from "react";

interface CityStats {
  open: number;
  fixed_30d: number;
  fixed_total: number;
}

// Placeholder until the public map lands: proves the Worker, D1 and the seed are wired up.
export function App() {
  const [stats, setStats] = useState<CityStats | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    fetch("/api/stats")
      .then((res) => (res.ok ? res.json() : Promise.reject(res.status)))
      .then(setStats)
      .catch(() => setFailed(true));
  }, []);

  return (
    <main className="shell">
      <h1>Streetwise</h1>
      <p className="muted">Colombo city maintenance map (example data)</p>
      {failed && <p>Could not load the totals.</p>}
      {!failed && !stats && <p className="muted">Loading totals…</p>}
      {stats && (
        <dl className="totals">
          <div><dt>Open</dt><dd>{stats.open}</dd></div>
          <div><dt>Fixed, last 30 days</dt><dd>{stats.fixed_30d}</dd></div>
          <div><dt>Fixed in total</dt><dd>{stats.fixed_total}</dd></div>
        </dl>
      )}
    </main>
  );
}
