// Staff and admin calls, with the same timeouts and retry rules as api.ts. The session is an
// HttpOnly cookie the browser sends by itself. A 401 means the session ended (it expired, or
// access was removed), so StaffApp goes back to the sign-in screen.

import { ApiError, get, post, query } from "../api";
import type { Account, AdminZone, AuditEntry, Queue, ReportDetail, Role, Settings, StaffUser } from "./types";

export const SIGNED_OUT_EVENT = "streetwise:signed-out";

export type ReviewAction = "approve" | "edit" | "reject" | "merge" | "in-progress" | "fixed";

async function signedIn<T>(call: Promise<T>): Promise<T> {
  try {
    return await call;
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) window.dispatchEvent(new Event(SIGNED_OUT_EVENT));
    throw error;
  }
}

const part = encodeURIComponent;

export const staffApi = {
  me: () => get<{ user: StaffUser }>("/api/auth/me").then((r) => r.user),
  signIn: (email: string, password: string) =>
    post<{ user: StaffUser }>("/api/auth/signin", { email, password }).then((r) => r.user),
  signOut: () => post("/api/auth/signout"),

  queue: () => signedIn(get<Queue>("/api/staff/queue")),
  report: (id: string) => signedIn(get<ReportDetail>(`/api/staff/reports/${part(id)}`)),
  act: (id: string, action: ReviewAction, body: object = {}) =>
    signedIn(post<{ id: string; status: string }>(`/api/staff/reports/${part(id)}/${action}`, body)),

  zones: () => signedIn(get<{ zones: AdminZone[] }>("/api/admin/zones")).then((r) => r.zones),
  updateZone: (id: string, change: { status: string; pause_reason?: string; paused_until?: string }) =>
    signedIn(post(`/api/admin/zones/${part(id)}`, change)),
  settings: () => signedIn(get<Settings>("/api/admin/settings")),
  saveSettings: (changes: Partial<Settings>) => signedIn(post<Settings>("/api/admin/settings", changes)),
  accounts: () => signedIn(get<{ users: Account[] }>("/api/admin/users")).then((r) => r.users),
  addAccount: (account: { email: string; password: string; role: Role }) =>
    signedIn(post<{ user: Account }>("/api/admin/users", account)),
  changeAccount: (id: number, change: { role?: Role; active?: boolean; password?: string }) =>
    signedIn(post<{ user: Account }>(`/api/admin/users/${id}`, change)),
  audit: (filters: { actor: string; report: string }) =>
    signedIn(get<{ entries: AuditEntry[] }>(`/api/admin/audit${query(filters)}`)).then((r) => r.entries),
};
