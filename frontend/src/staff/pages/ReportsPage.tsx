import { useEffect, useMemo, useState } from "react";
import { api, errorMessage } from "../../api";
import { EmptyState, ErrorState, PriorityBadge, Skeleton } from "../../components/bits";
import { STATUS_NAMES, timeAgo, typeLabels } from "../../format";
import type { CityConfig, PublicReport } from "../../types";
import { usePolling } from "../../usePolling";
import { Link } from "../navigation";
import { type ReviewAction, staffApi } from "../staffApi";

const REFRESH_MS = 15_000;
const STATUSES = ["published", "in_progress", "fixed"] as const;

function ReportRow({ report, label, zone, busy, onAct }: {
  report: PublicReport;
  label: string;
  zone: string;
  busy: boolean;
  onAct: (action: ReviewAction) => void;
}) {
  return (
    <div className="report-row work-row">
      <PriorityBadge priority={report.priority} fixed={report.status === "fixed"} />
      <span className="report-row-main">
        <Link to={`/staff/review/${encodeURIComponent(report.id)}`} className="report-row-title">
          {label} <span className="mono muted">{report.id}</span>
        </Link>
        <span className="report-row-text">{report.text}</span>
        <span className="report-row-meta">
          {STATUS_NAMES[report.status]} · {zone} · {timeAgo(report.created_at)}
          {report.voices > 1 && ` · ${report.voices} people`}
        </span>
      </span>
      <span className="work-buttons">
        {report.status === "published" && (
          <button type="button" className="btn btn-small" disabled={busy} onClick={() => onAct("in-progress")}>
            In progress
          </button>
        )}
        {report.status !== "fixed" && (
          <button type="button" className="btn btn-small btn-ok" disabled={busy} onClick={() => onAct("fixed")}>
            Fixed
          </button>
        )}
      </span>
    </div>
  );
}

export function ReportsPage({ config }: { config: CityConfig }) {
  const [zone, setZone] = useState("");
  const [status, setStatus] = useState("published");
  const [type, setType] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const zones = usePolling(api.zones, 60_000);
  const reports = usePolling(() => api.reports({ zone, status, type }), REFRESH_MS);
  const labels = useMemo(() => typeLabels(config.report_types), [config]);
  const zoneNames = useMemo(() => Object.fromEntries((zones.data ?? []).map((z) => [z.id, z.name])), [zones.data]);
  const { refresh } = reports;

  useEffect(refresh, [zone, status, type, refresh]);

  async function act(report: PublicReport, action: ReviewAction) {
    setBusyId(report.id);
    try {
      await staffApi.act(report.id, action);
      setMessage(`${report.id} is now ${action === "fixed" ? "fixed" : "in progress"}. The public map follows within seconds.`);
      refresh();
    } catch (error) {
      setMessage(`${report.id}: ${errorMessage(error)}`);
    } finally {
      setBusyId(null);
    }
  }

  return (
    <>
      <header className="staff-head">
        <h1>Reports</h1>
        <p className="muted">Published reports: start work and mark them fixed. Fixed ones show for 30 days.</p>
      </header>

      <div className="filter-bar">
        <div className="field">
          <label htmlFor="filter-zone">Zone</label>
          <select id="filter-zone" value={zone} onChange={(e) => setZone(e.target.value)}>
            <option value="">All zones</option>
            {(zones.data ?? []).map((z) => <option key={z.id} value={z.id}>{z.name}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="filter-status">Status</label>
          <select id="filter-status" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All</option>
            {STATUSES.map((s) => <option key={s} value={s}>{STATUS_NAMES[s]}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="filter-type">Type</label>
          <select id="filter-type" value={type} onChange={(e) => setType(e.target.value)}>
            <option value="">All types</option>
            {config.report_types.map((t) => <option key={t.key} value={t.key}>{t.label}</option>)}
          </select>
        </div>
      </div>

      {message && <p className="notice notice-ok" role="status">{message}</p>}
      {reports.loading && <Skeleton lines={5} />}
      {reports.error && !reports.data && <ErrorState message={reports.error} onRetry={refresh} />}
      {reports.data && reports.data.length === 0 && <EmptyState title="No reports match these filters" />}
      {reports.data && reports.data.length > 0 && (
        <>
          <p className="muted small">{reports.data.length} reports</p>
          <ul className="report-list">
            {reports.data.map((report) => (
              <li key={report.id}>
                <ReportRow report={report} label={labels[report.type] ?? report.type}
                  zone={zoneNames[report.zone] ?? report.zone} busy={busyId === report.id}
                  onAct={(action) => act(report, action)} />
              </li>
            ))}
          </ul>
        </>
      )}
    </>
  );
}
