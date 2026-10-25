import { STATUS_NAMES, timeAgo } from "../format";
import type { PublicReport, Zone } from "../types";
import { EmptyState, PriorityBadge } from "./bits";

interface Props {
  reports: PublicReport[];
  zones: Zone[];
  typeLabels: Record<string, string>;
  selectedId: string | null;
  freshIds: Set<string>;
  onSelect: (id: string) => void;
}

// The list alternative to the map: every report on the map, as keyboard-friendly buttons.
export function ReportList({ reports, zones, typeLabels, selectedId, freshIds, onSelect }: Props) {
  if (reports.length === 0) {
    return <EmptyState title="No reports match these filters" hint="Try another type, or show recently fixed reports." />;
  }
  const zoneNames = Object.fromEntries(zones.map((z) => [z.id, z.name]));
  return (
    <ul className="report-list" aria-label={`${reports.length} reports`}>
      {reports.map((report) => (
        <li key={report.id} className={freshIds.has(report.id) ? "fresh" : undefined}>
          <button
            type="button"
            className="report-row"
            aria-current={report.id === selectedId}
            onClick={() => onSelect(report.id)}
          >
            <PriorityBadge priority={report.priority} fixed={report.status === "fixed"} />
            <span className="report-row-main">
              <span className="report-row-title">{typeLabels[report.type] ?? report.type}</span>
              <span className="report-row-text">{report.text}</span>
              <span className="report-row-meta">
                {zoneNames[report.zone] ?? report.zone} · {STATUS_NAMES[report.status]} · {timeAgo(report.created_at)}
                {report.is_example && <span className="tag">Example</span>}
              </span>
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}
