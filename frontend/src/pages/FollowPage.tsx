import { useEffect, useState } from "react";
import { ApiError, api, errorMessage } from "../api";
import { ErrorState, PriorityBadge, Skeleton } from "../components/bits";
import { PausedNotice } from "../components/ZoneNotices";
import { STATUS_NAMES, formatDateTime } from "../format";
import type { CityConfig, FollowData } from "../types";

const REFRESH_MS = 30_000;

function Photo({ id, token }: { id: string; token: string }) {
  const [src, setSrc] = useState<string | null>(null);
  useEffect(() => {
    api.photo(id, token).then(setSrc).catch(() => setSrc(null));
  }, [id, token]);
  return src ? <img className="photo" src={src} alt="The photo you sent" /> : null;
}

function NotFound() {
  return (
    <div className="state state-error" role="alert">
      <p className="state-title">This follow link does not work</p>
      <p className="state-hint">Check that you copied the whole link, including the part after "?t=".</p>
    </div>
  );
}

export function FollowPage({ reportId, token, config }: { reportId: string; token: string; config: CityConfig | null }) {
  const [data, setData] = useState<FollowData | null>(null);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    const load = () => api.follow(reportId, token).then(setData).catch(setError);
    load();
    const timer = setInterval(load, REFRESH_MS);
    return () => clearInterval(timer);
  }, [reportId, token]);

  const typeLabel = config?.report_types.find((t) => t.key === data?.type)?.label ?? data?.type;

  return (
    <main className="page">
      <a className="back" href="/">← Streetwise map</a>
      <h1>Your report <span className="mono">{reportId}</span></h1>

      {!data && !error && <Skeleton lines={6} />}
      {!data && error instanceof ApiError && error.status === 404 && <NotFound />}
      {!data && Boolean(error) && !(error instanceof ApiError && error.status === 404) && (
        <ErrorState message={errorMessage(error)} onRetry={() => window.location.reload()} />
      )}

      {data && (
        <>
          <section className="follow-summary">
            <p className="status-pill" data-status={data.status}>{STATUS_NAMES[data.status]}</p>
            <div className="row">
              <PriorityBadge priority={data.priority} fixed={data.status === "fixed"} />
              <span>{typeLabel}{data.zone && ` · ${data.zone.name}`}</span>
            </div>
            <blockquote className="quote">{data.text}</blockquote>
            {data.has_photo && <Photo id={data.id} token={token} />}
            {data.zone?.status === "paused" && data.status !== "fixed" && <PausedNotice zone={data.zone} />}
            {data.merged_into && (
              <p className="notice">
                This report was merged into <strong className="mono">{data.merged_into.id}</strong>, which is about the same
                problem. That report is now: {STATUS_NAMES[data.merged_into.status]}.
              </p>
            )}
          </section>

          <h2>Progress</h2>
          <ol className="timeline">
            {data.timeline.map((step, index) => (
              <li key={index} className={`timeline-step step-${step.step}`}>
                <p className="timeline-title">{step.title}</p>
                <p className="timeline-detail">{step.detail}</p>
                <time dateTime={step.at}>{formatDateTime(step.at)}</time>
              </li>
            ))}
          </ol>
          <p className="muted small">This page updates by itself. Keep the link private.</p>
        </>
      )}
    </main>
  );
}
