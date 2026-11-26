import type { CaseSummary } from "./types";

// TODO: send the Firebase ID token in the Authorization header (see lib/auth.ts).
export async function fetchCases(): Promise<CaseSummary[]> {
  const res = await fetch("/api/cases");
  if (res.status === 501) return []; // backend endpoint not built yet
  if (!res.ok) throw new Error(`GET /cases failed: ${res.status}`);
  return (await res.json()) as CaseSummary[];
}
