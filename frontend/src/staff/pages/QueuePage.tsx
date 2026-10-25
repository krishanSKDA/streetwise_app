import { useMemo, useState } from "react";
import { api } from "../../api";
import { EmptyState, ErrorState, PriorityBadge, Skeleton } from "../../components/bits";
import { STATUS_NAMES, timeAgo, typeLabels } from "../../format";
import type { CityConfig } from "../../types";
import { usePolling } from "../../usePolling";
import { REASON_NAMES } from "../describe";
import { Link } from "../navigation";
import { staffApi } from "../staffApi";
import type { QueueItem, QueueReason } from "../types";

const REFRESH_MS = 15_000;
const REASONS = Object.keys(REASON_NAMES) as QueueReason[];

function QueueRow({ item, label, zone }: { item: QueueItem; label: string; zone: string }) {
  return (
    <Link to={`/staff/review/${encodeURIComponent(item.id)}`} className="report-row">
      <PriorityBadge priority={item.priority} />
      <span className="report-row-main">
        <span className="report-row-title">
          {label} <span className="muted">· {zone} · {timeAgo(item.created_at)}</span>
          {item.status !== "needs_review" && <span className="tag">{STATUS_NAMES[item.status]}</span>}
        </span>
        <span className="report-row-text">{item.text}</span>
        <span className="reason-tags">
          {item.reasons.map((reason) => (
            <span key={reason} className={`reason reason-${reason}`}>{REASON_NAMES[reason]}</span>
          ))}
        </span>
      </span>
    </Link>
  );
}

export function QueuePage({ config }: { config: CityConfig }) {
  const queue = usePolling(staffApi.queue, REFRESH_MS);
  const zones = usePolling(api.zones, 5 * 60_000);
  const zoneNames = useMemo(() => Object.fromEntries((zones.data ?? []).map((z) => [z.id, z.name])), [zones.data]);
  const [reason, setReason] = useState<QueueReason | null>(null);
  const labels = useMemo(() => typeLabels(config.report_types), [config]);
  const counts = queue.data?.counts;
  const items = (queue.data?.items ?? []).filter((item) => !reason || item.reasons.includes(reason));

  return (
    <>
      <header className="staff-head">
        <h1>Needs a person</h1>
        <p className="muted">Most urgent first, then oldest. Updates by itself.</p>
      </header>

      {queue.data && counts && (
        <div className="chips queue-filters" role="group" aria-label="Show reports by reason">
          <button type="button" className="chip" aria-pressed={reason === null} onClick={() => setReason(null)}>
            All <span className="count">{queue.data.items.length}</span>
          </button>
          {REASONS.map((r) => (
            <button key={r} type="button" className="chip" aria-pressed={reason === r} onClick={() => setReason(r)}>
              {REASON_NAMES[r]} <span className="count">{counts[r]}</span>
            </button>
          ))}
        </div>
      )}

      {queue.error && queue.data && <p className="notice" role="status">Updates paused: {queue.error}. Retrying.</p>}
      {queue.loading && <Skeleton lines={4} />}
      {queue.error && !queue.data && <ErrorState message={queue.error} onRetry={queue.refresh} />}
      {queue.data && items.length === 0 && (
        <EmptyState
          title={reason ? `Nothing marked ${REASON_NAMES[reason].toLowerCase()}` : "The queue is clear"}
          hint="Reports that need a person appear here by themselves."
        />
      )}
      {items.length > 0 && (
        <ul className="report-list">
          {items.map((item) => (
            <li key={item.id}>
              <QueueRow item={item} label={labels[item.type] ?? item.type} zone={zoneNames[item.zone] ?? item.zone} />
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
