import { type FormEvent, useState } from "react";
import { errorMessage } from "../api";
import { staffApi } from "./staffApi";
import type { StaffUser } from "./types";

// A wrong password and an unknown email get the same message from the server, and too many
// tries are slowed down there too; this screen only shows what the server says.
export function SignIn({ onSignedIn }: { onSignedIn: (user: StaffUser) => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onSignedIn(await staffApi.signIn(email, password));
    } catch (reason) {
      setError(errorMessage(reason));
      setBusy(false);
    }
  }

  return (
    <main className="page signin">
      <a className="back" href="/">← Public map</a>
      <h1>Staff sign in</h1>
      <p className="muted">For Streetwise staff and admins. Citizens do not need an account.</p>
      <form className="stack" onSubmit={submit}>
        <div className="field">
          <label htmlFor="signin-email">Email</label>
          <input id="signin-email" type="email" autoComplete="username" required value={email}
            onChange={(e) => setEmail(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="signin-password">Password</label>
          <input id="signin-password" type="password" autoComplete="current-password" required value={password}
            onChange={(e) => setPassword(e.target.value)} />
        </div>
        {error && <p className="form-errors" role="alert">{error}</p>}
        <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
      </form>
    </main>
  );
}
