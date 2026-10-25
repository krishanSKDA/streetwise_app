import { Suspense, lazy, useEffect, useState } from "react";
import { api, errorMessage } from "./api";
import { ErrorState } from "./components/bits";
import { FollowPage } from "./pages/FollowPage";
import type { CityConfig } from "./types";

// The map page carries MapLibre; loading it lazily keeps the follow page light.
const MapPage = lazy(() => import("./pages/MapPage").then((m) => ({ default: m.MapPage })));
// Citizens never download the staff screens.
const StaffApp = lazy(() => import("./staff/StaffApp").then((m) => ({ default: m.StaffApp })));

const FOLLOW_PATH = /^\/follow\/([A-Z0-9-]+)\/?$/;

function Loading() {
  return <div className="boot" role="status">Loading Streetwise…</div>;
}

export function App() {
  const [config, setConfig] = useState<CityConfig | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.config().then(setConfig).catch((reason) => setError(errorMessage(reason)));
  }, []);

  const follow = window.location.pathname.match(FOLLOW_PATH);
  if (follow) {
    const token = new URLSearchParams(window.location.search).get("t") ?? "";
    return <FollowPage reportId={follow[1]} token={token} config={config} />;
  }

  if (error) {
    return (
      <main className="page">
        <ErrorState message={error} onRetry={() => window.location.reload()} />
      </main>
    );
  }
  if (!config) return <Loading />;
  const isStaff = window.location.pathname === "/staff" || window.location.pathname.startsWith("/staff/");
  return (
    <Suspense fallback={<Loading />}>
      {isStaff ? <StaffApp config={config} /> : <MapPage config={config} />}
    </Suspense>
  );
}
