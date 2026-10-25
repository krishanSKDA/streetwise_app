// Small shared pieces: priority badge and the loading, empty and error states.

import { PRIORITY_NAMES } from "../format";

export function PriorityBadge({ priority, fixed = false }: { priority: number; fixed?: boolean }) {
  return (
    <span className={`priority ${fixed ? "priority-fixed" : `p${priority}`}`} title={PRIORITY_NAMES[priority]}>
      <span className="priority-number">P{priority}</span>
      <span className="priority-name">{PRIORITY_NAMES[priority]}</span>
    </span>
  );
}

export function Skeleton({ lines = 3 }: { lines?: number }) {
  return (
    <div className="skeleton" aria-busy="true" aria-label="Loading">
      {Array.from({ length: lines }, (_, i) => (
        <div key={i} className="skeleton-line" />
      ))}
    </div>
  );
}

export function EmptyState({ title, hint }: { title: string; hint?: string }) {
  return (
    <div className="state">
      <p className="state-title">{title}</p>
      {hint && <p className="state-hint">{hint}</p>}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="state state-error" role="alert">
      <p className="state-title">{message}</p>
      {onRetry && (
        <button type="button" className="btn btn-small" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}
