// The Authority Desk API client (spec 007 contracts/desk-api.md). Every call sends the signed-in
// admin's token; the backend refuses anything else.
import { getToken } from "./auth";
import type {
  CaseStatus,
  Department,
  Identity,
  Me,
  Outcome,
  Stats,
  TicketDetail,
  TicketFilters,
  TicketSort,
  TicketPage,
  TimelineEntry,
} from "./types";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const token = await getToken();
  if (!token) throw new ApiError(401, "Please sign in.");
  const res = await fetch(`/api${path}`, {
    method,
    headers: {
      authorization: `Bearer ${token}`,
      ...(body === undefined ? {} : { "content-type": "application/json" }),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const json: unknown = await res.json().catch(() => null);
  if (!res.ok) {
    const detail =
      json && typeof json === "object" && "detail" in json && typeof json.detail === "string"
        ? json.detail
        : `Request failed (${res.status})`;
    throw new ApiError(res.status, detail);
  }
  // A page that is not the backend (for example the site's own index.html, when /api is not
  // connected to a backend yet) answers 200 with no JSON. Say so instead of handing pages null.
  if (json === null) {
    throw new ApiError(502, "The desk could not reach its backend. Please try again later.");
  }
  return json as T;
}

export const fetchMe = () => call<Me>("GET", "/desk/me");

export const fetchDepartments = () => call<Department[]>("GET", "/desk/departments");

export function fetchTickets(
  filters: TicketFilters,
  sort: TicketSort = "risk",
  cursor = 0,
): Promise<TicketPage> {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(filters)) if (v) q.set(k, v);
  if (sort !== "risk") q.set("sort", sort);
  if (cursor) q.set("cursor", String(cursor));
  const qs = q.toString();
  return call<TicketPage>("GET", `/desk/tickets${qs ? `?${qs}` : ""}`);
}

export const fetchTicket = (id: number) => call<TicketDetail>("GET", `/desk/tickets/${id}`);

/** Logged on the server before the details are returned (FR-030). */
export const fetchIdentity = (id: number) => call<Identity>("GET", `/desk/tickets/${id}/identity`);

export function updateTicket(
  id: number,
  change: { status?: CaseStatus; outcome?: Outcome; departments?: string[] },
): Promise<TicketDetail> {
  return call<TicketDetail>("PATCH", `/desk/tickets/${id}`, change);
}

export const addNote = (id: number, note: string) =>
  call<TimelineEntry>("POST", `/desk/tickets/${id}/notes`, { note });

export function fetchStats(from?: string, to?: string): Promise<Stats> {
  const q = new URLSearchParams();
  if (from) q.set("from", from);
  if (to) q.set("to", to);
  const qs = q.toString();
  return call<Stats>("GET", `/desk/stats${qs ? `?${qs}` : ""}`);
}
