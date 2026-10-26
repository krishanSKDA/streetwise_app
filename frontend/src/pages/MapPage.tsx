import type { MapLibreMap } from "maplibre-gl";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import { ErrorState, Skeleton } from "../components/bits";
import { Filters, type ShowFilter } from "../components/Filters";
import { ReportCard } from "../components/ReportCard";
import { ReportForm } from "../components/ReportForm";
import { ReportList } from "../components/ReportList";
import { Totals } from "../components/Totals";
import { ReplayControls, asOfThen, openAt, replayMoment } from "../components/Replay";
import { TrendChart } from "../components/TrendChart";
import { WeeklySummary } from "../components/WeeklySummary";
import { ZoneNotices } from "../components/ZoneNotices";
import { MapView, type Pin } from "../map/MapView";
import type { CityConfig, PublicReport } from "../types";
import { usePolling } from "../usePolling";

const LIVE_REFRESH_MS = 10_000;
const ZONE_REFRESH_MS = 60_000;
const FRESH_MS = 4_000;

function matches(report: PublicReport, type: string | null, show: ShowFilter): boolean {
  if (type && report.type !== type) return false;
  if (show === "open") return report.status !== "fixed";
  if (show === "fixed") return report.status === "fixed";
  return true;
}

// Ids that appeared since the last refresh, so the list can fade them in.
function useFreshIds(reports: PublicReport[] | null): Set<string> {
  const seen = useRef<Set<string> | null>(null);
  const [fresh, setFresh] = useState<Set<string>>(new Set());
  useEffect(() => {
    if (!reports) return;
    const ids = new Set(reports.map((r) => r.id));
    if (seen.current) {
      const added = new Set([...ids].filter((id) => !seen.current!.has(id)));
      if (added.size > 0) {
        setFresh(added);
        setTimeout(() => setFresh(new Set()), FRESH_MS);
      }
    }
    seen.current = ids;
  }, [reports]);
  return fresh;
}

function Brand({ city }: { city: string }) {
  return (
    <header className="brand">
      <h1>Streetwise <span className="brand-city">{city}</span></h1>
      <p className="muted small">
        City maintenance, live. Pins with an <span className="tag">Example</span> tag are starter pack data.
      </p>
      <a className="staff-link small" href="/staff">Staff sign in</a>
    </header>
  );
}

export function MapPage({ config }: { config: CityConfig }) {
  const reports = usePolling(api.reports, LIVE_REFRESH_MS);
  const stats = usePolling(api.stats, LIVE_REFRESH_MS);
  const zones = usePolling(api.zones, ZONE_REFRESH_MS);
  const [type, setType] = useState<string | null>(null);
  const [show, setShow] = useState<ShowFilter>("open");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [reporting, setReporting] = useState(false);
  const [pin, setPin] = useState<Pin | null>(null);
  const map = useRef<MapLibreMap | null>(null);
  const freshIds = useFreshIds(reports.data);

  const [replayDay, setReplayDay] = useState<number | null>(null); // null: live
  const [replaying, setReplaying] = useState(false);

  const typeLabels = useMemo(() => Object.fromEntries(config.report_types.map((t) => [t.key, t.label])), [config]);
  const visible = useMemo(() => (reports.data ?? []).filter((r) => matches(r, type, show)), [reports.data, type, show]);
  const replayed = useMemo(() => {
    if (replayDay === null) return null;
    const moment = replayMoment(replayDay);
    return (reports.data ?? []).filter((r) => (!type || r.type === type) && openAt(r, moment)).map(asOfThen);
  }, [reports.data, type, replayDay]);
  const selected = reports.data?.find((r) => r.id === selectedId) ?? null;

  const pinAtMapCentre = useCallback(() => {
    const centre = map.current?.getCenter();
    if (centre) setPin({ lat: centre.lat, lng: centre.lng });
  }, []);

  function finishReporting() {
    setReporting(false);
    setPin(null);
    reports.refresh();
    stats.refresh();
  }

  return (
    <div className="app">
      <MapView
        config={config}
        reports={replayed ?? visible}
        zones={zones.data ?? []}
        selectedId={selectedId}
        onSelect={setSelectedId}
        picking={reporting}
        pin={pin}
        onPick={setPin}
        onReady={(instance) => (map.current = instance)}
      />
      {reporting && !pin && <p className="map-hint" role="status">Tap the map where the problem is</p>}
      {replayed && replayDay !== null && (
        <ReplayControls day={replayDay} playing={replaying} openCount={replayed.length} onDay={setReplayDay}
          onPlaying={setReplaying} onClose={() => { setReplaying(false); setReplayDay(null); }} />
      )}

      <aside className="panel" aria-label="Reports">
        <Brand city={config.city} />
        <Totals stats={stats.data} labels={config.metrics} error={stats.error} />
        <TrendChart zones={zones.data ?? []} />
        <WeeklySummary onSelect={setSelectedId} />
        <ZoneNotices zones={zones.data ?? []} />

        {reporting ? (
          <ReportForm config={config} pin={pin} onPin={setPin} pinAtMapCentre={pinAtMapCentre} onDone={finishReporting} />
        ) : (
          <>
            <button type="button" className="btn btn-primary btn-report" onClick={() => setReporting(true)}>
              Report a problem
            </button>
            <Filters types={config.report_types} type={type} onType={setType} show={show} onShow={setShow} />
            {replayDay === null && reports.data && (
              <button type="button" className="btn btn-small replay-start" onClick={() => { setReplayDay(0); setReplaying(true); }}>
                ▶ Replay the last 30 days
              </button>
            )}
            {reports.error && reports.data && <p className="notice" role="status">Live updates paused: {reports.error}. Retrying.</p>}
            {reports.loading && <Skeleton lines={5} />}
            {reports.error && !reports.data && <ErrorState message={reports.error} onRetry={reports.refresh} />}
            {replayDay !== null && (
              <p className="notice">
                Replaying: the map shows the reports that were open on each day. Use the controls on the map, or close
                them to go back to live.
              </p>
            )}
            {reports.data && replayDay === null && (
              <ReportList
                reports={visible}
                zones={zones.data ?? []}
                typeLabels={typeLabels}
                selectedId={selectedId}
                freshIds={freshIds}
                onSelect={setSelectedId}
              />
            )}
          </>
        )}
      </aside>

      {selected && (
        <ReportCard
          report={selected}
          zone={zones.data?.find((z) => z.id === selected.zone)}
          typeLabel={typeLabels[selected.type] ?? selected.type}
          onClose={() => setSelectedId(null)}
        />
      )}
    </div>
  );
}
