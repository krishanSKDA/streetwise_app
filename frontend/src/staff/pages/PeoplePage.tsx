import { type FormEvent, useState } from "react";
import { errorDetails } from "../../api";
import { ErrorState, Skeleton } from "../../components/bits";
import { formatDay } from "../../format";
import { usePolling } from "../../usePolling";
import { staffApi } from "../staffApi";
import type { Account, Role, StaffUser } from "../types";

function Errors({ errors }: { errors: string[] }) {
  if (errors.length === 0) return null;
  return <ul className="form-errors" role="alert">{errors.map((e) => <li key={e}>{e}</li>)}</ul>;
}

function AddPerson({ onAdded }: { onAdded: () => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<Role>("staff");
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setErrors([]);
    try {
      await staffApi.addAccount({ email, password, role });
      setEmail("");
      setPassword("");
      onAdded();
    } catch (error) {
      setErrors(errorDetails(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="settings-section" onSubmit={submit} aria-labelledby="add-person">
      <h2 id="add-person">Add a person</h2>
      <div className="field">
        <label htmlFor="new-email">Email</label>
        <input id="new-email" type="email" required autoComplete="off" value={email} onChange={(e) => setEmail(e.target.value)} />
      </div>
      <div className="field">
        <label htmlFor="new-password">First password (12 characters or more; tell them in person)</label>
        <input id="new-password" type="password" required minLength={12} autoComplete="new-password" value={password}
          onChange={(e) => setPassword(e.target.value)} />
      </div>
      <div className="field">
        <label htmlFor="new-role">Role</label>
        <select id="new-role" value={role} onChange={(e) => setRole(e.target.value as Role)}>
          <option value="staff">Staff: queue and reports</option>
          <option value="admin">Admin: also zones, settings, audit log and people</option>
        </select>
      </div>
      <Errors errors={errors} />
      <button type="submit" className="btn btn-primary" disabled={busy}>Add</button>
    </form>
  );
}

function PersonRow({ account, isMe, onChanged }: { account: Account; isMe: boolean; onChanged: () => void }) {
  const [password, setPassword] = useState("");
  const [settingPassword, setSettingPassword] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);

  async function change(update: { role?: Role; active?: boolean; password?: string }) {
    setBusy(true);
    setErrors([]);
    try {
      await staffApi.changeAccount(account.id, update);
      setSettingPassword(false);
      setPassword("");
      onChanged();
    } catch (error) {
      setErrors(errorDetails(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <li className={`person ${account.active ? "" : "person-removed"}`}>
      <div className="person-main">
        <p className="report-row-title">{account.email}{isMe && <span className="tag">You</span>}</p>
        <p className="muted small">
          {account.active ? `Added ${formatDay(account.created_at)}` : "Access removed"}
        </p>
      </div>
      <div className="button-row">
        <label className="sr-only" htmlFor={`role-${account.id}`}>Role of {account.email}</label>
        <select id={`role-${account.id}`} value={account.role} disabled={isMe || busy || !account.active}
          onChange={(e) => change({ role: e.target.value as Role })}>
          <option value="staff">Staff</option>
          <option value="admin">Admin</option>
        </select>
        {!isMe && (
          <button type="button" className={`btn btn-small ${account.active ? "btn-danger" : ""}`} disabled={busy}
            onClick={() => change({ active: !account.active })}>
            {account.active ? "Remove access" : "Restore access"}
          </button>
        )}
        {account.active && (
          <button type="button" className="btn btn-small" onClick={() => setSettingPassword(!settingPassword)}>
            New password
          </button>
        )}
      </div>
      {settingPassword && (
        <form className="follow-link" onSubmit={(e) => { e.preventDefault(); change({ password }); }}>
          <label className="sr-only" htmlFor={`password-${account.id}`}>New password for {account.email}</label>
          <input id={`password-${account.id}`} type="password" minLength={12} required autoComplete="new-password"
            placeholder="12 characters or more" value={password} onChange={(e) => setPassword(e.target.value)} />
          <button type="submit" className="btn btn-small" disabled={busy}>Set</button>
        </form>
      )}
      <Errors errors={errors} />
    </li>
  );
}

export function PeoplePage({ me }: { me: StaffUser }) {
  const accounts = usePolling(staffApi.accounts, 60_000);
  return (
    <>
      <header className="staff-head">
        <h1>People</h1>
        <p className="muted">
          Removing access signs the person out at once. The account is kept so the audit log still says who did what.
        </p>
      </header>
      <div className="people">
        <section aria-label="Accounts">
          {accounts.loading && <Skeleton lines={3} />}
          {accounts.error && !accounts.data && <ErrorState message={accounts.error} onRetry={accounts.refresh} />}
          {accounts.data && (
            <ul className="person-list">
              {accounts.data.map((account) => (
                <PersonRow key={`${account.id}-${account.role}-${account.active}`} account={account}
                  isMe={account.id === me.id} onChanged={accounts.refresh} />
              ))}
            </ul>
          )}
        </section>
        <AddPerson onAdded={accounts.refresh} />
      </div>
    </>
  );
}
