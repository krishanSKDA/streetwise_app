// Every call has a timeout. Reads retry once on a network failure; writes never retry,
// so a slow connection cannot send the same report twice.

import type {
  CityConfig,
  CreatedReport,
  DailyCount,
  FollowData,
  Forecast,
  PublicReport,
  Stats,
  WeeklySummaryData,
  Zone,
} from "./types";

const READ_TIMEOUT_MS = 8000;
const WRITE_TIMEOUT_MS = 20000; // a report waits for triage, which may take up to about 8 s
const READ_RETRIES = 1;

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    readonly details: string[] = [],
  ) {
    super(message);
  }
}

async function request<T>(path: string, init: RequestInit, timeoutMs: number): Promise<T> {
  const response = await fetch(path, { ...init, signal: AbortSignal.timeout(timeoutMs) });
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(response.status, body?.message ?? "Something went wrong", body?.details ?? []);
  }
  return body as T;
}

export async function get<T>(path: string): Promise<T> {
  for (let attempt = 0; ; attempt++) {
    try {
      return await request<T>(path, {}, READ_TIMEOUT_MS);
    } catch (error) {
      const isNetworkFailure = !(error instanceof ApiError);
      if (!isNetworkFailure || attempt >= READ_RETRIES) throw error;
    }
  }
}

export function post<T>(path: string, body: unknown = {}): Promise<T> {
  return request<T>(
    path,
    { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) },
    WRITE_TIMEOUT_MS,
  );
}

// "?type=pothole&zone=Z-01" from the filters that are set; "" when none are.
export function query(params: Record<string, string>): string {
  const set = Object.entries(params).filter(([, value]) => value !== "");
  return set.length ? `?${new URLSearchParams(set)}` : "";
}

export const api = {
  config: () => get<CityConfig>("/api/config"),
  zones: () => get<{ zones: Zone[] }>("/api/zones").then((r) => r.zones),
  stats: () => get<Stats>("/api/stats"),
  daily: (zone: string) => get<{ days: DailyCount[] }>(`/api/stats/daily${query({ zone })}`).then((r) => r.days),
  forecast: () => get<Forecast>("/api/stats/forecast"),
  // The first visit of the day may wait for the model, so it gets the longer write timeout.
  summary: () => request<WeeklySummaryData>("/api/summary/weekly", {}, WRITE_TIMEOUT_MS),
  reports: (filters: Record<string, string> = {}) =>
    get<{ reports: PublicReport[] }>(`/api/reports${query(filters)}`).then((r) => r.reports),
  photo: (id: string, token?: string) =>
    get<{ photo: string }>(`/api/reports/${encodeURIComponent(id)}/photo${token ? `?token=${encodeURIComponent(token)}` : ""}`).then(
      (r) => r.photo,
    ),
  follow: (id: string, token: string) =>
    get<FollowData>(`/api/reports/${encodeURIComponent(id)}/follow?token=${encodeURIComponent(token)}`),
  createReport: (report: { text: string; lat: number; lng: number; photo: string | null }) =>
    post<CreatedReport>("/api/reports", report),
};

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof DOMException && error.name === "TimeoutError") return "Streetwise took too long to answer";
  return "Could not reach Streetwise. Check your connection.";
}

// Every problem the server listed (for example each wrong field), or one message.
export function errorDetails(error: unknown): string[] {
  return error instanceof ApiError && error.details.length ? error.details : [errorMessage(error)];
}
