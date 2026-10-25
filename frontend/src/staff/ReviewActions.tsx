import { useState } from "react";
import { errorDetails } from "../api";
import { PRIORITY_NAMES } from "../format";
import type { CityConfig, Status } from "../types";
import { type ReviewAction, staffApi } from "./staffApi";
import type { ReportDetail } from "./types";

// Which actions to offer for each status. The server has the same rules and has the last word.
const OFFERED: Record<string, Status[]> = {
  approve: ["needs_review", "rejected", "published"],
  edit: ["needs_review", "published", "in_progress", "rejected"],
  reject: ["needs_review", "published", "rejected"],
  merge: ["needs_review", "published", "in_progress", "rejected"],
  "in-progress": ["published"],
  fixed: ["published", "in_progress"],
};

interface Props {
  detail: ReportDetail;
  config: CityConfig;
  onQueueDone: (message: string) => void; // approve, reject, merge: open the next report
  onChanged: (message: string) => void; // edit, progress: stay and reload
}

function approveLabel(status: Status, hasEdits: boolean): string {
  if (status === "rejected") return "Restore and publish";
  if (status === "published") return "Keep it as its own report";
  return hasEdits ? "Save changes and publish" : "Approve and publish";
}

export function ReviewActions({ detail, config, onQueueDone, onChanged }: Props) {
  const { report } = detail;
  const [type, setType] = useState(report.type);
  const [size, setSize] = useState(report.size ?? "");
  const [priority, setPriority] = useState(report.priority);
  const [reason, setReason] = useState("");
  const [mergeInto, setMergeInto] = useState("");
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);

  const offered = (action: ReviewAction) => OFFERED[action].includes(report.status);
  const edits: { type?: string; size?: string; priority?: number } = {};
  if (type !== report.type) edits.type = type;
  if (size && size !== report.size) edits.size = size;
  if (priority !== report.priority) edits.priority = priority;
  const hasEdits = Object.keys(edits).length > 0;
  const showApprove = offered("approve") && (report.status !== "published" || report.reviewed_at === null);

  async function run(action: ReviewAction, body: object, message: string) {
    setBusy(true);
    setErrors([]);
    try {
      await staffApi.act(report.id, action, body);
      const opensNext = action === "approve" || action === "reject" || action === "merge";
      (opensNext ? onQueueDone : onChanged)(message);
    } catch (error) {
      setErrors(errorDetails(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="actions">
      {errors.length > 0 && (
        <ul className="form-errors" role="alert">
          {errors.map((error) => <li key={error}>{error}</li>)}
        </ul>
      )}

      {offered("edit") && (
        <section className="action-group" aria-labelledby="decide-title">
          <h2 id="decide-title">Decision</h2>
          <div className="field-row">
            <div className="field">
              <label htmlFor="edit-type">Type</label>
              <select id="edit-type" value={type} onChange={(e) => setType(e.target.value)}>
                {config.report_types.map((t) => <option key={t.key} value={t.key}>{t.label}</option>)}
              </select>
            </div>
            <div className="field">
              <label htmlFor="edit-size">Size</label>
              <select id="edit-size" value={size} onChange={(e) => setSize(e.target.value)}>
                {!report.size && <option value="">Not recorded</option>}
                {config.sizes.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </div>
          </div>
          <div className="field">
            <label htmlFor="edit-priority">Priority</label>
            <select id="edit-priority" value={priority} onChange={(e) => setPriority(Number(e.target.value))}>
              {[5, 4, 3, 2, 1].map((p) => <option key={p} value={p}>{p}: {PRIORITY_NAMES[p]}</option>)}
            </select>
          </div>
          <div className="button-row">
            {showApprove && (
              <button type="button" className="btn btn-primary" disabled={busy}
                onClick={() => run("approve", edits, `${report.id} is published.`)}>
                {approveLabel(report.status, hasEdits)}
              </button>
            )}
            {hasEdits && (
              <button type="button" className="btn" disabled={busy} onClick={() => run("edit", edits, "Changes saved.")}>
                Save changes only
              </button>
            )}
          </div>
        </section>
      )}

      {offered("reject") && (
        <section className="action-group" aria-labelledby="reject-title">
          <h2 id="reject-title">Reject</h2>
          <div className="field">
            <label htmlFor="reject-reason">Reason (the citizen sees this on their follow page)</label>
            <textarea id="reject-reason" rows={2} maxLength={200} value={reason} onChange={(e) => setReason(e.target.value)}
              placeholder="For example: private land, not a city road" />
          </div>
          <button type="button" className="btn btn-danger" disabled={busy || reason.trim().length < 3}
            onClick={() => run("reject", { reason }, `${report.id} is rejected.`)}>
            {report.status === "rejected" ? "Keep rejected" : report.status === "published" ? "Take off the map and reject" : "Reject"}
          </button>
        </section>
      )}

      {offered("merge") && (
        <section className="action-group" aria-labelledby="merge-title">
          <h2 id="merge-title">Merge into another report</h2>
          {detail.duplicates.length === 0 && <p className="muted small">No similar open report within 150 m.</p>}
          <ul className="duplicates">
            {detail.duplicates.map((d) => (
              <li key={d.id}>
                <p className="small">
                  <strong className="mono">{d.id}</strong> · {d.distance_m} m away · {Math.round(d.similarity * 100)}% same words
                </p>
                <p className="report-row-text">{d.text}</p>
                <button type="button" className="btn btn-small" disabled={busy}
                  onClick={() => run("merge", { into: d.id }, `${report.id} is merged into ${d.id}.`)}>
                  Merge into {d.id}
                </button>
              </li>
            ))}
          </ul>
          <div className="field">
            <label htmlFor="merge-into">Or merge into report id</label>
            <div className="follow-link">
              <input id="merge-into" type="text" value={mergeInto} placeholder="SW-…"
                onChange={(e) => setMergeInto(e.target.value.toUpperCase())} />
              <button type="button" className="btn btn-small" disabled={busy || !mergeInto.trim()}
                onClick={() => run("merge", { into: mergeInto.trim() }, `${report.id} is merged into ${mergeInto.trim()}.`)}>
                Merge
              </button>
            </div>
          </div>
        </section>
      )}

      {(offered("in-progress") || offered("fixed")) && (
        <section className="action-group" aria-labelledby="progress-title">
          <h2 id="progress-title">Work</h2>
          <div className="button-row">
            {offered("in-progress") && (
              <button type="button" className="btn" disabled={busy}
                onClick={() => run("in-progress", {}, "Marked in progress. The public map shows it.")}>
                Mark in progress
              </button>
            )}
            {offered("fixed") && (
              <button type="button" className="btn btn-ok" disabled={busy}
                onClick={() => run("fixed", {}, "Marked fixed. The public totals move within seconds.")}>
                Mark fixed
              </button>
            )}
          </div>
        </section>
      )}

      {report.status === "fixed" && <p className="muted">This report is fixed. Nothing more to do.</p>}
      {report.status === "merged" && <p className="muted">This report is merged. Work on the main report instead.</p>}
    </div>
  );
}
