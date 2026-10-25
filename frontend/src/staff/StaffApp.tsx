import { type ReactNode, useEffect, useState } from "react";
import { ApiError, errorMessage } from "../api";
import { ErrorState } from "../components/bits";
import type { CityConfig } from "../types";
import { Link, navigate, usePath } from "./navigation";
import { AuditPage } from "./pages/AuditPage";
import { PeoplePage } from "./pages/PeoplePage";
import { QueuePage } from "./pages/QueuePage";
import { ReportsPage } from "./pages/ReportsPage";
import { ReviewPage } from "./pages/ReviewPage";
import { SettingsPage } from "./pages/SettingsPage";
import { ZonesPage } from "./pages/ZonesPage";
import { SignIn } from "./SignIn";
import { SIGNED_OUT_EVENT, staffApi } from "./staffApi";
import type { StaffUser } from "./types";

const STAFF_LINKS = [
  { to: "/staff", label: "Queue" },
  { to: "/staff/reports", label: "Reports" },
];
// Shown to admins only. The server checks the role on every call, whatever the menu shows.
const ADMIN_LINKS = [
  { to: "/staff/zones", label: "Zones" },
  { to: "/staff/settings", label: "Settings" },
  { to: "/staff/audit", label: "Audit log" },
  { to: "/staff/people", label: "People" },
];

const REVIEW_PATH = /^\/staff\/review\/([^/]+)\/?$/;

function isCurrent(to: string, path: string): boolean {
  if (to === "/staff") return path === "/staff" || path === "/staff/" || REVIEW_PATH.test(path);
  return path.startsWith(to);
}

function screen(path: string, user: StaffUser, config: CityConfig): ReactNode {
  const review = path.match(REVIEW_PATH);
  if (review) return <ReviewPage reportId={decodeURIComponent(review[1])} config={config} />;
  if (path.startsWith("/staff/reports")) return <ReportsPage config={config} />;
  if (user.role === "admin") {
    if (path.startsWith("/staff/zones")) return <ZonesPage />;
    if (path.startsWith("/staff/settings")) return <SettingsPage />;
    if (path.startsWith("/staff/audit")) return <AuditPage config={config} />;
    if (path.startsWith("/staff/people")) return <PeoplePage me={user} />;
  }
  return <QueuePage config={config} />;
}

function Layout({ user, path, onSignOut, children }: { user: StaffUser; path: string; onSignOut: () => void; children: ReactNode }) {
  const links = user.role === "admin" ? [...STAFF_LINKS, ...ADMIN_LINKS] : STAFF_LINKS;
  return (
    <div className="staff">
      <header className="staff-bar">
        <Link to="/staff" className="staff-brand">Streetwise <span>staff</span></Link>
        <nav aria-label="Staff screens">
          <ul className="staff-nav">
            {links.map((link) => (
              <li key={link.to}>
                <Link to={link.to} aria-current={isCurrent(link.to, path) ? "page" : undefined}>{link.label}</Link>
              </li>
            ))}
          </ul>
        </nav>
        <div className="staff-user">
          <span className="muted small">{user.email} · {user.role}</span>
          <button type="button" className="btn btn-small" onClick={onSignOut}>Sign out</button>
        </div>
      </header>
      <main className="staff-main">{children}</main>
    </div>
  );
}

export function StaffApp({ config }: { config: CityConfig }) {
  const [user, setUser] = useState<StaffUser | null | undefined>(undefined); // undefined while checking
  const [error, setError] = useState<string | null>(null);
  const path = usePath();

  useEffect(() => {
    staffApi
      .me()
      .then(setUser)
      .catch((reason) => (reason instanceof ApiError && reason.status === 401 ? setUser(null) : setError(errorMessage(reason))));
    const signedOut = () => setUser(null);
    window.addEventListener(SIGNED_OUT_EVENT, signedOut);
    return () => window.removeEventListener(SIGNED_OUT_EVENT, signedOut);
  }, []);

  async function signOut() {
    await staffApi.signOut().catch(() => undefined); // signed out locally either way
    setUser(null);
    navigate("/staff");
  }

  if (error) {
    return (
      <main className="page">
        <ErrorState message={error} onRetry={() => window.location.reload()} />
      </main>
    );
  }
  if (user === undefined) return <div className="boot" role="status">Checking your sign-in…</div>;
  if (user === null) return <SignIn onSignedIn={setUser} />;
  return (
    <Layout user={user} path={path} onSignOut={signOut}>
      {screen(path, user, config)}
    </Layout>
  );
}
