// The 30 day chart: reports received and reports fixed per day, for the city or one zone.
// Plain SVG, no chart library. Every value is also in the table under the chart, so the
// hover readout only adds convenience; the arrow keys move it for keyboard users.

import { type KeyboardEvent, type PointerEvent, useEffect, useState } from "react";
import { api, errorMessage } from "../api";
import type { DailyCount, Forecast, Zone } from "../types";
import { usePolling } from "../usePolling";
import { EmptyState, ErrorState, Skeleton } from "./bits";

const WIDTH = 360;
const HEIGHT = 160;
const PLOT = { left: 28, right: 62, top: 10, bottom: 22 }; // the right margin holds the line labels
const SERIES = [
  { key: "reported", label: "Reported", className: "series-reported" },
  { key: "fixed", label: "Fixed", className: "series-fixed" },
] as const;
const DAY = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });

function dayLabel(date: string): string {
  return DAY.format(new Date(`${date}T00:00:00Z`));
}

// A round top for the axis whose half is a whole number too: 7 -> 8, 14 -> 20, 140 -> 150.
function niceMax(value: number): number {
  if (value <= 4) return 4;
  const step = value <= 10 ? 2 : value <= 50 ? 10 : 10 ** Math.floor(Math.log10(value)) / 2;
  return Math.ceil(value / step) * step;
}

function Chart({ days }: { days: DailyCount[] }) {
  const [active, setActive] = useState<number | null>(null);
  const plotWidth = WIDTH - PLOT.left - PLOT.right;
  const plotHeight = HEIGHT - PLOT.top - PLOT.bottom;
  const top = niceMax(Math.max(...days.flatMap((d) => [d.reported, d.fixed])));
  const x = (index: number) => PLOT.left + (index / (days.length - 1)) * plotWidth;
  const y = (value: number) => PLOT.top + plotHeight - (value / top) * plotHeight;
  const point = (key: "reported" | "fixed", index: number) => `${x(index)},${y(days[index][key])}`;
  // Today is not over, so its segment is dashed: a dip there is not a real drop.
  const fullDays = (key: "reported" | "fixed") => days.slice(0, -1).map((_, i) => point(key, i)).join(" ");
  const today = (key: "reported" | "fixed") => `${point(key, days.length - 2)} ${point(key, days.length - 1)}`;
  const last = days[days.length - 1];
  const isToday = (index: number) => index === days.length - 1;

  function onPointerMove(event: PointerEvent<SVGRectElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const ratio = (event.clientX - box.left) / box.width;
    setActive(Math.max(0, Math.min(days.length - 1, Math.round(ratio * (days.length - 1)))));
  }

  function onKeyDown(event: KeyboardEvent<SVGSVGElement>) {
    const step = event.key === "ArrowLeft" ? -1 : event.key === "ArrowRight" ? 1 : 0;
    if (!step) return;
    event.preventDefault();
    setActive((current) => Math.max(0, Math.min(days.length - 1, (current ?? days.length - 1) + step)));
  }

  const shown = active === null ? null : days[active];
  return (
    <div className="trend-chart">
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" tabIndex={0}
        aria-label="Reports and fixes per day. Use the left and right arrow keys to read each day; the same numbers are in the table below."
        onKeyDown={onKeyDown} onFocus={() => setActive(days.length - 1)} onBlur={() => setActive(null)}>
        {[0, top / 2, top].map((tick) => (
          <g key={tick} className="trend-grid">
            <line x1={PLOT.left} x2={PLOT.left + plotWidth} y1={y(tick)} y2={y(tick)} />
            <text x={PLOT.left - 6} y={y(tick)} dy="0.32em" textAnchor="end">{tick}</text>
          </g>
        ))}
        {[0, Math.floor((days.length - 1) / 2), days.length - 1].map((index) => (
          <text key={index} className="trend-axis" x={x(index)} y={HEIGHT - 6}
            textAnchor={index === 0 ? "start" : index === days.length - 1 ? "end" : "middle"}>
            {dayLabel(days[index].date)}
          </text>
        ))}
        {SERIES.map((series) => (
          <g key={series.key} className={series.className}>
            <polyline className="trend-line" points={fullDays(series.key)} />
            <polyline className="trend-line trend-line-today" points={today(series.key)} />
            <text className="trend-label" x={x(days.length - 1) + 8} y={y(last[series.key])}
              dy={series.key === "fixed" && Math.abs(y(last.fixed) - y(last.reported)) < 12 ? "1.1em" : "0.32em"}>
              {series.label}
            </text>
          </g>
        ))}
        {shown && active !== null && (
          <g className="trend-cursor">
            <line x1={x(active)} x2={x(active)} y1={PLOT.top} y2={PLOT.top + plotHeight} />
            {SERIES.map((series) => (
              <circle key={series.key} className={series.className} cx={x(active)} cy={y(shown[series.key])} r={4} />
            ))}
          </g>
        )}
        <rect className="trend-hit" x={PLOT.left} y={PLOT.top} width={plotWidth} height={plotHeight}
          onPointerMove={onPointerMove} onPointerLeave={() => setActive(null)} />
      </svg>
      {shown && active !== null && (
        <div className="trend-tooltip" role="status"
          style={{ left: `${(x(active) / WIDTH) * 100}%`, transform: `translateX(${active > days.length / 2 ? "-100%" : "0"})` }}>
          <p className="trend-tooltip-date">{dayLabel(shown.date)}{isToday(active) && ", so far"}</p>
          {SERIES.map((series) => (
            <p key={series.key} className={series.className}>
              <span className="line-key" aria-hidden="true" /> <strong>{shown[series.key]}</strong> {series.label.toLowerCase()}
            </p>
          ))}
        </div>
      )}
    </div>
  );
}

function Table({ days }: { days: DailyCount[] }) {
  return (
    <details className="trend-table">
      <summary>Show as a table</summary>
      <div className="table-wrap">
        <table className="audit">
          <thead><tr><th scope="col">Day</th><th scope="col">Reported</th><th scope="col">Fixed</th></tr></thead>
          <tbody>
            {[...days].reverse().map((day) => (
              <tr key={day.date}>
                <td>{dayLabel(day.date)}{day === days[days.length - 1] && " (so far)"}</td>
                <td>{day.reported}</td>
                <td>{day.fixed}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}

// Expected reports per zone for the next 7 days, with how far off the same method was last
// week, so the number reads as an estimate, not a promise.
function ForecastTable() {
  const [data, setData] = useState<Forecast | null>(null);
  const [error, setError] = useState<string | null>(null);
  const load = () => {
    setError(null);
    api.forecast().then(setData).catch((reason) => setError(errorMessage(reason)));
  };
  useEffect(load, []);

  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!data) return <Skeleton lines={2} />;
  const expected = data.zones.reduce((sum, z) => sum + z.expected, 0);
  const off = data.zones.reduce((sum, z) => sum + z.last_week.error, 0);
  return (
    <section className="forecast" aria-labelledby="forecast-title">
      <h3 id="forecast-title">Next 7 days, forecast</h3>
      <p className="small">
        About <strong className="tabular">{Math.round(expected)}</strong> new reports expected.{" "}
        <span className="muted">
          The average day of the last 3 weeks, times 7. Tried on last week, it was off by {Math.round(off)} reports in total.
        </span>
      </p>
      <div className="table-wrap">
        <table className="audit">
          <thead>
            <tr><th scope="col">Zone</th><th scope="col">Expected</th><th scope="col">Last week: forecast / actual</th></tr>
          </thead>
          <tbody>
            {data.zones.map((zone) => (
              <tr key={zone.id}>
                <td>{zone.name}</td>
                <td className="tabular">{zone.expected}</td>
                <td className="tabular">{zone.last_week.predicted} / {zone.last_week.actual}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Trend({ zones }: { zones: Zone[] }) {
  const [zone, setZone] = useState("");
  const daily = usePolling(() => api.daily(zone), 60_000);
  const { refresh } = daily;

  useEffect(refresh, [zone, refresh]);

  const days = daily.data;
  const totals = days && {
    reported: days.reduce((sum, d) => sum + d.reported, 0),
    fixed: days.reduce((sum, d) => sum + d.fixed, 0),
  };
  return (
    <>
      <div className="trend-controls">
        <label htmlFor="trend-zone" className="sr-only">Zone</label>
        <select id="trend-zone" value={zone} onChange={(e) => setZone(e.target.value)}>
          <option value="">Whole city</option>
          {zones.map((z) => <option key={z.id} value={z.id}>{z.name}</option>)}
        </select>
        <ul className="trend-legend" aria-label="Legend">
          {SERIES.map((series) => (
            <li key={series.key} className={series.className}><span className="line-key" aria-hidden="true" /> {series.label}</li>
          ))}
        </ul>
      </div>
      {daily.loading && <Skeleton lines={2} />}
      {daily.error && !days && <ErrorState message={daily.error} onRetry={refresh} />}
      {days && totals && totals.reported + totals.fixed === 0 && <EmptyState title="Nothing reported or fixed in these 30 days" />}
      {days && totals && totals.reported + totals.fixed > 0 && (
        <>
          <p className="small">
            <strong className="tabular">{totals.reported}</strong> reported, <strong className="tabular">{totals.fixed}</strong> fixed
            in the last 30 days. <span className="muted">Days are UTC dates.</span>
          </p>
          <Chart days={days} />
          <Table days={days} />
        </>
      )}
      <ForecastTable />
    </>
  );
}

// Closed by default: the first view does not need the chart, so it loads only when opened.
export function TrendChart({ zones }: { zones: Zone[] }) {
  const [open, setOpen] = useState(false);
  return (
    <details className="trend" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>Last 30 days and next 7</summary>
      {open && <Trend zones={zones} />}
    </details>
  );
}
