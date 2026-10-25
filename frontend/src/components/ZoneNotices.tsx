import { formatDay } from "../format";
import type { Zone, ZoneSummary } from "../types";

export function PausedNotice({ zone }: { zone: ZoneSummary }) {
  return (
    <p className="notice notice-paused">
      <strong>{zone.name} is paused</strong>
      {zone.paused_until && <> until {formatDay(zone.paused_until)}</>}
      {zone.pause_reason && <>: {zone.pause_reason}</>}. Reports there are kept and handled when the crew is back.
    </p>
  );
}

export function ZoneNotices({ zones }: { zones: Zone[] }) {
  const paused = zones.filter((z) => z.status === "paused");
  if (paused.length === 0) return null;
  return (
    <div className="zone-notices">
      {paused.map((zone) => (
        <PausedNotice key={zone.id} zone={zone} />
      ))}
    </div>
  );
}
