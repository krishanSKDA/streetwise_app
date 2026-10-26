// Replay: a time slider that plays the last 30 days on the map. A report is drawn on a day
// if it was received by the end of that day and not yet fixed then. No extra request: the
// public list already has every report's received and fixed times.

import { useEffect } from "react";
import type { PublicReport } from "../types";

export const REPLAY_DAYS = 30;
const DAY_MS = 24 * 60 * 60 * 1000;
const STEP_MS = 700;
const DAY = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short" });

export function replayMoment(day: number, now = Date.now()): number {
  return now - (REPLAY_DAYS - day) * DAY_MS;
}

export function openAt(report: PublicReport, moment: number): boolean {
  const fixedAt = report.fixed_at ? Date.parse(report.fixed_at) : Infinity;
  return Date.parse(report.created_at) <= moment && fixedAt > moment;
}

// As the report looked then: one fixed later was still open on that day.
export function asOfThen(report: PublicReport): PublicReport {
  return report.status === "fixed" ? { ...report, status: "published" } : report;
}

interface Props {
  day: number;
  playing: boolean;
  openCount: number;
  onDay: (day: number) => void;
  onPlaying: (playing: boolean) => void;
  onClose: () => void;
}

export function ReplayControls({ day, playing, openCount, onDay, onPlaying, onClose }: Props) {
  useEffect(() => {
    if (!playing) return;
    if (day >= REPLAY_DAYS) {
      onPlaying(false);
      return;
    }
    const timer = setTimeout(() => onDay(day + 1), STEP_MS);
    return () => clearTimeout(timer);
  }, [playing, day, onDay, onPlaying]);

  const label = day === REPLAY_DAYS ? "Today" : DAY.format(replayMoment(day));
  return (
    <div className="replay" role="group" aria-label="Replay the last 30 days">
      <button type="button" className="btn btn-small btn-primary replay-play" aria-label={playing ? "Pause" : "Play"}
        onClick={() => {
          if (!playing && day >= REPLAY_DAYS) onDay(0); // play again from the start
          onPlaying(!playing);
        }}>
        {playing ? "❚❚" : "▶"}
      </button>
      <input type="range" min={0} max={REPLAY_DAYS} step={1} value={day} aria-label="Day"
        aria-valuetext={`${label}, ${openCount} open`}
        onChange={(e) => {
          onPlaying(false);
          onDay(Number(e.target.value));
        }} />
      <p className="replay-label" aria-live="polite">
        <strong>{label}</strong> <span className="tabular">{openCount}</span> open
      </p>
      <button type="button" className="icon-btn" aria-label="Back to live" onClick={onClose}>×</button>
    </div>
  );
}
