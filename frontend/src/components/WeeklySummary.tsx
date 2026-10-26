// The week in a few sentences. Every sentence links to the reports it is based on; choosing
// an id opens that report's card. Closed by default, so it costs nothing until opened.

import { useEffect, useState } from "react";
import { api, errorMessage } from "../api";
import { formatDay } from "../format";
import type { WeeklySummaryData } from "../types";
import { EmptyState, ErrorState, Skeleton } from "./bits";

const SHOWN_IDS = 4;

function Sources({ ids, onSelect }: { ids: string[]; onSelect: (id: string) => void }) {
  const [all, setAll] = useState(false);
  const shown = all ? ids : ids.slice(0, SHOWN_IDS);
  return (
    <span className="sources">
      {shown.map((id) => (
        <button key={id} type="button" className="source mono" onClick={() => onSelect(id)}
          aria-label={`Open report ${id}`}>{id}</button>
      ))}
      {!all && ids.length > SHOWN_IDS && (
        <button type="button" className="source source-more" onClick={() => setAll(true)}>
          +{ids.length - SHOWN_IDS} more
        </button>
      )}
    </span>
  );
}

function Summary({ onSelect }: { onSelect: (id: string) => void }) {
  const [data, setData] = useState<WeeklySummaryData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const load = () => {
    setError(null);
    api.summary().then(setData).catch((reason) => setError(errorMessage(reason)));
  };
  useEffect(load, []);

  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!data) return <Skeleton lines={2} />;
  if (data.sentences.length === 0) return <EmptyState title="No public reports in the last 7 days" />;
  return (
    <>
      <ul className="summary">
        {data.sentences.map((sentence, index) => (
          <li key={index}>
            <p>{sentence.text}</p>
            <Sources ids={sentence.report_ids} onSelect={onSelect} />
          </li>
        ))}
      </ul>
      <p className="muted small">
        {formatDay(data.from)} to {formatDay(data.to)}.{" "}
        {data.written_by === "model"
          ? "Written by the AI from the week's numbers, and checked: every number comes from the data."
          : "Written by plain rules from the week's numbers (the AI was not available)."}
      </p>
    </>
  );
}

export function WeeklySummary({ onSelect }: { onSelect: (id: string) => void }) {
  const [open, setOpen] = useState(false);
  return (
    <details className="trend" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>This week, in short</summary>
      {open && <Summary onSelect={onSelect} />}
    </details>
  );
}
