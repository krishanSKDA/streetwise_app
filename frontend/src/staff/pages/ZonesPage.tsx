import { type FormEvent, useState } from "react";
import { errorDetails } from "../../api";
import { ErrorState, Skeleton } from "../../components/bits";
import { formatDay } from "../../format";
import { usePolling } from "../../usePolling";
import { staffApi } from "../staffApi";
import type { AdminZone } from "../types";

const TODAY = new Date().toISOString().slice(0, 10);

function ZoneCard({ zone, onSaved }: { zone: AdminZone; onSaved: () => void }) {
  const [editing, setEditing] = useState(false);
  const [reason, setReason] = useState(zone.pause_reason ?? "");
  const [until, setUntil] = useState(zone.paused_until ?? "");
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);
  const paused = zone.status === "paused";

  async function save(change: { status: string; pause_reason?: string; paused_until?: string }) {
    setBusy(true);
    setErrors([]);
    try {
      await staffApi.updateZone(zone.id, change);
      setEditing(false);
      onSaved();
    } catch (error) {
      setErrors(errorDetails(error));
    } finally {
      setBusy(false);
    }
  }

  function pause(event: FormEvent) {
    event.preventDefault();
    save({ status: "paused", pause_reason: reason, paused_until: until });
  }

  return (
    <li className={`zone-card ${paused ? "zone-paused" : ""}`}>
      <header className="zone-card-head">
        <h2>{zone.name} <span className="mono muted small">{zone.id}</span></h2>
        <span className="status-pill" data-status={paused ? "needs_review" : "fixed"}>{paused ? "Paused" : "Active"}</span>
      </header>
      <p className="muted small">{zone.crew}</p>
      <p className="zone-counts">
        <span><strong>{zone.open}</strong> open</span>
        <span><strong>{zone.needs_review}</strong> waiting for a person</span>
      </p>
      {paused && !editing && (
        <p className="notice notice-paused">
          <strong>{zone.pause_reason}</strong>. Until {zone.paused_until ? formatDay(zone.paused_until) : "further notice"}.
        </p>
      )}

      {errors.length > 0 && (
        <ul className="form-errors" role="alert">{errors.map((e) => <li key={e}>{e}</li>)}</ul>
      )}

      {editing ? (
        <form className="stack" onSubmit={pause}>
          <div className="field">
            <label htmlFor={`reason-${zone.id}`}>Why is it paused? (shown on the public map)</label>
            <input id={`reason-${zone.id}`} type="text" maxLength={120} required value={reason}
              onChange={(e) => setReason(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor={`until-${zone.id}`}>Paused until</label>
            <input id={`until-${zone.id}`} type="date" min={TODAY} required value={until}
              onChange={(e) => setUntil(e.target.value)} />
          </div>
          <div className="button-row">
            <button type="submit" className="btn btn-primary" disabled={busy}>Save pause</button>
            <button type="button" className="btn" onClick={() => setEditing(false)}>Cancel</button>
          </div>
        </form>
      ) : (
        <div className="button-row">
          <button type="button" className="btn btn-small" onClick={() => setEditing(true)}>
            {paused ? "Change pause" : "Pause this zone"}
          </button>
          {paused && (
            <button type="button" className="btn btn-small btn-ok" disabled={busy} onClick={() => save({ status: "active" })}>
              Make active
            </button>
          )}
        </div>
      )}
    </li>
  );
}

export function ZonesPage() {
  const zones = usePolling(staffApi.zones, 30_000);
  return (
    <>
      <header className="staff-head">
        <h1>Zones</h1>
        <p className="muted">A paused zone shows on the public map, and new reports there are told so.</p>
      </header>
      {zones.loading && <Skeleton lines={3} />}
      {zones.error && !zones.data && <ErrorState message={zones.error} onRetry={zones.refresh} />}
      {zones.data && (
        <ul className="zone-grid">
          {zones.data.map((zone) => <ZoneCard key={`${zone.id}-${zone.status}-${zone.paused_until}`} zone={zone} onSaved={zones.refresh} />)}
        </ul>
      )}
    </>
  );
}
