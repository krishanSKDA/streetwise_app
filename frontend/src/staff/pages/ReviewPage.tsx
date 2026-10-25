import { Suspense, lazy, useCallback, useEffect, useMemo, useState } from "react";
import { ApiError, errorMessage } from "../../api";
import { EmptyState, ErrorState, PriorityBadge, Skeleton } from "../../components/bits";
import { Photo } from "../../components/ReportCard";
import { DECIDED_BY_NAMES, PRIORITY_NAMES, STATUS_NAMES, formatDateTime, timeAgo, typeLabels } from "../../format";
import type { CityConfig } from "../../types";
import { REASON_NAMES, describe, who } from "../describe";
import { Link, navigate } from "../navigation";
import { ReviewActions } from "../ReviewActions";
import { staffApi } from "../staffApi";
import type { ReportDetail } from "../types";

// MapLibre is large; only this screen needs it, so the queue and admin screens stay light.
const MiniMap = lazy(() => import("../../map/MiniMap").then((m) => ({ default: m.MiniMap })));

function Facts({ detail, labels }: { detail: ReportDetail; labels: Record<string, string> }) {
  const { report, zone } = detail;
  const voices = 1 + detail.merged_reports.length;
  return (
    <dl className="facts">
      <div><dt>Type</dt><dd>{labels[report.type] ?? report.type}</dd></div>
      <div><dt>Size</dt><dd>{report.size ?? "Not recorded"}</dd></div>
      <div><dt>Priority</dt><dd>{report.priority} of 5, {PRIORITY_NAMES[report.priority].toLowerCase()}</dd></div>
      <div>
        <dt>Zone</dt>
        <dd>{zone ? `${zone.name} (${zone.crew})` : report.zone_id}{zone?.status === "paused" && " · paused"}</dd>
      </div>
      <div><dt>AI confidence</dt><dd>{report.confidence === null ? "Not recorded" : `${Math.round(report.confidence * 100)}%`}</dd></div>
      <div><dt>Decided by</dt><dd>{DECIDED_BY_NAMES[report.decided_by]}</dd></div>
      <div><dt>Received</dt><dd>{formatDateTime(report.created_at)} · {timeAgo(report.created_at)}</dd></div>
      <div><dt>Reported by</dt><dd>{voices === 1 ? "1 person" : `${voices} people`}</dd></div>
    </dl>
  );
}

export function ReviewPage({ reportId, config }: { reportId: string; config: CityConfig }) {
  const [detail, setDetail] = useState<ReportDetail | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [message, setMessage] = useState<string | null>(null);
  const labels = useMemo(() => typeLabels(config.report_types), [config]);

  const load = useCallback(() => {
    staffApi
      .report(reportId)
      .then((value) => {
        setDetail(value);
        setError(null);
      })
      .catch(setError);
  }, [reportId]);

  useEffect(() => {
    setDetail(null);
    load();
  }, [load]);

  // After approve, reject or merge the next report in the queue opens, as staff expect.
  async function openNext(done: string) {
    const queue = await staffApi.queue().catch(() => null);
    const next = queue?.items.find((item) => item.id !== reportId);
    setMessage(next ? `${done} Next report:` : `${done} The queue is clear.`);
    navigate(next ? `/staff/review/${encodeURIComponent(next.id)}` : "/staff");
  }

  function changed(done: string) {
    setMessage(done);
    load();
  }

  const notFound = error instanceof ApiError && error.status === 404;
  return (
    <>
      <Link to="/staff" className="back">← Queue</Link>
      {message && <p className="notice notice-ok" role="status">{message}</p>}
      {!detail && !error && <Skeleton lines={6} />}
      {!detail && notFound && <EmptyState title={`No report with the id ${reportId}`} hint="It may have been typed wrongly." />}
      {!detail && Boolean(error) && !notFound && <ErrorState message={errorMessage(error)} onRetry={load} />}

      {detail && (
        <div className="review">
          <section className="review-main" aria-labelledby="review-title">
            <header className="review-head">
              <PriorityBadge priority={detail.report.priority} fixed={detail.report.status === "fixed"} />
              <h1 id="review-title">
                {labels[detail.report.type] ?? detail.report.type} <span className="mono muted">{detail.report.id}</span>
              </h1>
              <p className="status-pill" data-status={detail.report.status}>{STATUS_NAMES[detail.report.status]}</p>
              {detail.report.is_example && <span className="tag">Example</span>}
            </header>

            {detail.reasons.length > 0 && (
              <p className="reason-tags">
                {detail.reasons.map((reason) => (
                  <span key={reason} className={`reason reason-${reason}`}>{REASON_NAMES[reason]}</span>
                ))}
              </p>
            )}
            {detail.report.merged_into && (
              <p className="notice">
                Merged into <Link to={`/staff/review/${encodeURIComponent(detail.report.merged_into)}`}>{detail.report.merged_into}</Link>.
              </p>
            )}

            <blockquote className="quote">{detail.report.text}</blockquote>
            {detail.report.has_photo && <Photo reportId={detail.report.id} />}
            <Suspense fallback={<div className="mini-map" aria-hidden="true" />}>
              <MiniMap lat={detail.report.lat} lng={detail.report.lng} nearby={detail.duplicates} />
            </Suspense>
            <Facts detail={detail} labels={labels} />

            <div className="ai-reason">
              <h2>Why it was sorted this way</h2>
              <p>{detail.report.reason ?? "No reason recorded."}</p>
              {detail.report.triaged_by === "rules" && (
                <p className="muted small">Keyword rules decided: the model was off, failed or did not answer in time.</p>
              )}
            </div>

            <h2>History</h2>
            {detail.events.length === 0 && <p className="muted">No history: this is example data from the starter pack.</p>}
            <ol className="history">
              {detail.events.map((event, index) => (
                <li key={index}>
                  <time dateTime={event.created_at}>{formatDateTime(event.created_at)}</time>
                  <span><strong>{who(event)}</strong> · {describe(event, labels)}</span>
                </li>
              ))}
            </ol>
          </section>

          <aside className="review-side" aria-label="Actions">
            <ReviewActions
              key={`${detail.report.id}-${detail.report.updated_at}`}
              detail={detail}
              config={config}
              onQueueDone={openNext}
              onChanged={changed}
            />
          </aside>
        </div>
      )}
    </>
  );
}
