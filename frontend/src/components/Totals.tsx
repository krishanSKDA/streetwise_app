import type { CityConfig, Stats } from "../types";
import { ErrorState } from "./bits";

interface Props {
  stats: Stats | null;
  labels: CityConfig["metrics"];
  error: string | null;
}

const ORDER: (keyof Stats)[] = ["open", "fixed_30d", "fixed_total"];

export function Totals({ stats, labels, error }: Props) {
  if (!stats && error) return <ErrorState message="Totals are unavailable right now" />;
  return (
    <dl className="totals" aria-live="polite">
      {ORDER.map((key) => (
        <div key={key} className={`total total-${key}`}>
          <dd className="total-value">{stats ? stats[key].toLocaleString("en-GB") : "–"}</dd>
          <dt className="total-label">{labels[key]}</dt>
        </div>
      ))}
    </dl>
  );
}
