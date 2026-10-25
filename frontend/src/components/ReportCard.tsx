import { useEffect, useRef, useState } from "react";
import { api, errorMessage } from "../api";
import { DECIDED_BY_NAMES, PRIORITY_NAMES, STATUS_NAMES, formatDateTime, timeAgo } from "../format";
import type { PublicReport, Zone } from "../types";
import { PriorityBadge } from "./bits";

interface Props {
  report: PublicReport;
  zone: Zone | undefined;
  typeLabel: string;
  onClose: () => void;
}

export function Photo({ reportId }: { reportId: string }) {
  const [src, setSrc] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api.photo(reportId).then(setSrc).catch((reason) => setError(errorMessage(reason)));
  }, [reportId]);
  if (error) return <p className="muted">Photo unavailable: {error}</p>;
  if (!src) return <div className="photo-placeholder" aria-label="Loading photo" />;
  return <img className="photo" src={src} alt="Photo sent with the report" />;
}

// A native modal dialog: Escape closes it, focus stays inside, the page behind is inert.
export function ReportCard({ report, zone, typeLabel, onClose }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);

  // No cleanup: a modal removed from the page leaves the top layer by itself, and calling
  // close() would fire onClose during React's development double-run of effects.
  useEffect(() => {
    if (!dialog.current!.open) dialog.current!.showModal();
  }, [report.id]);

  return (
    <dialog ref={dialog} className="card" aria-labelledby="card-title" onClose={onClose}>
      <header className="card-header">
        <PriorityBadge priority={report.priority} fixed={report.status === "fixed"} />
        <h2 id="card-title">{typeLabel}</h2>
        <button type="button" className="icon-btn" aria-label="Close" onClick={() => dialog.current?.close()}>
          ×
        </button>
      </header>
      <p className="card-text">{report.text}</p>
      {report.has_photo && <Photo reportId={report.id} />}
      <dl className="facts">
        <div><dt>Status</dt><dd>{STATUS_NAMES[report.status]}{report.fixed_at && `, ${formatDateTime(report.fixed_at)}`}</dd></div>
        <div><dt>Priority</dt><dd>{report.priority} of 5, {PRIORITY_NAMES[report.priority].toLowerCase()}</dd></div>
        <div><dt>Size</dt><dd>{report.size ?? "Not recorded"}</dd></div>
        <div><dt>Zone</dt><dd>{zone ? `${zone.name} (${zone.crew})` : report.zone}</dd></div>
        <div><dt>Reported</dt><dd>{formatDateTime(report.created_at)} · {timeAgo(report.created_at)}</dd></div>
        <div><dt>Decided by</dt><dd>{DECIDED_BY_NAMES[report.decided_by]}</dd></div>
        {report.voices > 1 && <div><dt>Reported by</dt><dd>{report.voices} people</dd></div>}
      </dl>
      <p className="card-id">Report {report.id}{report.is_example && " · example data from the starter pack"}</p>
    </dialog>
  );
}
