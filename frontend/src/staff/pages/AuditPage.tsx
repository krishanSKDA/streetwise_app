import { type FormEvent, useEffect, useMemo, useState } from "react";
import { EmptyState, ErrorState, Skeleton } from "../../components/bits";
import { formatDateTime, typeLabels } from "../../format";
import type { CityConfig } from "../../types";
import { usePolling } from "../../usePolling";
import { describe, who } from "../describe";
import { Link } from "../navigation";
import { staffApi } from "../staffApi";
import type { AuditEntry } from "../types";

const REFRESH_MS = 30_000;
const TARGET_NAMES = { zone: "Zone", settings: "Setting", user: "Account" };

function Target({ entry }: { entry: AuditEntry }) {
  if (entry.target_type === "report") {
    return <Link to={`/staff/review/${encodeURIComponent(entry.target_id)}`} className="mono">{entry.target_id}</Link>;
  }
  return <span>{TARGET_NAMES[entry.target_type]} <span className="mono">{entry.target_id}</span></span>;
}

export function AuditPage({ config }: { config: CityConfig }) {
  const [actor, setActor] = useState("");
  const [reportInput, setReportInput] = useState("");
  const [report, setReport] = useState("");
  const accounts = usePolling(staffApi.accounts, 5 * 60_000);
  const entries = usePolling(() => staffApi.audit({ actor, report }), REFRESH_MS);
  const labels = useMemo(() => typeLabels(config.report_types), [config]);
  const { refresh } = entries;

  useEffect(refresh, [actor, report, refresh]);

  function applyReport(event: FormEvent) {
    event.preventDefault();
    setReport(reportInput.trim().toUpperCase());
  }

  return (
    <>
      <header className="staff-head">
        <h1>Audit log</h1>
        <p className="muted">Who did what to which report or setting, newest first. The last 300 entries.</p>
      </header>

      <div className="filter-bar">
        <div className="field">
          <label htmlFor="audit-actor">Person</label>
          <select id="audit-actor" value={actor} onChange={(e) => setActor(e.target.value)}>
            <option value="">Everyone</option>
            <option value="system">Streetwise and citizens</option>
            {(accounts.data ?? []).map((a) => <option key={a.id} value={a.id}>{a.email}</option>)}
          </select>
        </div>
        <form className="field" onSubmit={applyReport}>
          <label htmlFor="audit-report">Report id</label>
          <div className="follow-link">
            <input id="audit-report" type="text" placeholder="SW-…" value={reportInput}
              onChange={(e) => setReportInput(e.target.value)} />
            <button type="submit" className="btn btn-small">Show</button>
            {report && (
              <button type="button" className="btn btn-small" onClick={() => { setReport(""); setReportInput(""); }}>
                Clear
              </button>
            )}
          </div>
        </form>
      </div>

      {entries.loading && <Skeleton lines={6} />}
      {entries.error && !entries.data && <ErrorState message={entries.error} onRetry={refresh} />}
      {entries.data && entries.data.length === 0 && <EmptyState title="Nothing logged for these filters" />}
      {entries.data && entries.data.length > 0 && (
        <div className="table-wrap">
          <table className="audit">
            <thead>
              <tr><th scope="col">When</th><th scope="col">Who</th><th scope="col">What</th><th scope="col">On</th></tr>
            </thead>
            <tbody>
              {entries.data.map((entry) => (
                <tr key={`${entry.target_type}-${entry.seq}`}>
                  <td><time dateTime={entry.created_at}>{formatDateTime(entry.created_at)}</time></td>
                  <td>{who(entry)}</td>
                  <td>{describe(entry, labels)}</td>
                  <td><Target entry={entry} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
