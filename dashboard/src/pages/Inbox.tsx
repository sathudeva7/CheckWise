import { type ReactNode, useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Alert, Clock, Coins, Inbox as InboxIcon } from "../components/Icons";
import { RiskTag, StatusTag } from "../components/RiskTag";
import { fetchDepartments, fetchTickets } from "../lib/api";
import type { Department, TicketFilters, TicketSort, TicketSummary } from "../lib/types";
import { RISKS, STATUSES } from "../lib/types";

/** The inbox reloads while the page is visible, so a new ticket shows within 10 s (SC-005). */
const REFRESH_MS = 10_000;

const TYPES = [
  "OTP",
  "IMP",
  "BNK",
  "APK",
  "JOB",
  "INV",
  "LOT",
  "LOAN",
  "ROM",
  "SHOP",
  "FAM",
  "INS",
];

/** How long ago the complaint was received. */
function received(hours: number): string {
  if (hours < 1) return "under 1 h ago";
  if (hours < 48) return `${hours} h ago`;
  return `${Math.floor(hours / 24)} d ago`;
}

function Stat(props: { icon: ReactNode; tone?: string; value: string; label: string }) {
  return (
    <div className="stat">
      <span className={`stat-icon ${props.tone ?? ""}`}>{props.icon}</span>
      <span>
        <div className="stat-value">{props.value}</div>
        <div className="stat-label">{props.label}</div>
      </span>
    </div>
  );
}

export function InboxPage() {
  const navigate = useNavigate();
  const [filters, setFilters] = useState<TicketFilters>({});
  const [sort, setSort] = useState<TicketSort>("risk");
  const [tickets, setTickets] = useState<TicketSummary[] | null>(null);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    fetchTickets(filters, sort)
      .then((page) => {
        setTickets(page.items);
        setError(null);
      })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)));
  }, [filters, sort]);

  useEffect(() => {
    load();
    const timer = setInterval(() => {
      if (document.visibilityState === "visible") load();
    }, REFRESH_MS);
    return () => clearInterval(timer);
  }, [load]);

  useEffect(() => {
    fetchDepartments()
      .then(setDepartments)
      .catch(() => setDepartments([]));
  }, []);

  const names = Object.fromEntries(departments.map((d) => [d.code, d.name]));
  const set = (key: keyof TicketFilters, value: string) =>
    setFilters({ ...filters, [key]: value || undefined });
  const filtered = Object.values(filters).some(Boolean);

  const list = tickets ?? [];
  const open = list.filter((t) => t.status !== "Closed");
  const urgent = open.filter((t) => t.risk === "Critical" || t.risk === "High").length;
  const fresh = list.filter((t) => t.status === "New").length;
  const lost = list.reduce((sum, t) => sum + (t.amount_lost ?? 0), 0);

  return (
    <section>
      <div className="page-head">
        <div>
          <h2>Tickets</h2>
          <p className="page-sub">
            Every department · {sort === "newest" ? "Newest first" : "Critical first"}
          </p>
        </div>
        <span className="live">
          <span className="live-dot" aria-hidden="true" />
          Live · updates every 10 seconds
        </span>
      </div>

      {tickets ? (
        <div className="stats" aria-label="Summary of the tickets shown">
          <Stat icon={<InboxIcon size={20} />} value={String(open.length)} label="Open tickets" />
          <Stat
            icon={<Alert size={20} />}
            tone="critical"
            value={String(urgent)}
            label="Critical or high, open"
          />
          <Stat
            icon={<Clock size={20} />}
            tone="info"
            value={String(fresh)}
            label="Not yet reviewed"
          />
          <Stat
            icon={<Coins size={20} />}
            tone="low"
            value={`LKR ${lost.toLocaleString()}`}
            label="Money reported lost"
          />
        </div>
      ) : null}

      <div className="toolbar">
        <label className="field">
          Department
          <select
            id="filter-department"
            aria-label="Department"
            value={filters.department ?? ""}
            onChange={(e) => set("department", e.target.value)}
          >
            <option value="">All departments</option>
            {departments.map((d) => (
              <option key={d.code} value={d.code}>
                {d.name}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          Status
          <select
            id="filter-status"
            aria-label="Status"
            value={filters.status ?? ""}
            onChange={(e) => set("status", e.target.value)}
          >
            <option value="">Any status</option>
            {STATUSES.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
        <label className="field">
          Risk
          <select
            id="filter-risk"
            aria-label="Risk"
            value={filters.risk ?? ""}
            onChange={(e) => set("risk", e.target.value)}
          >
            <option value="">Any risk</option>
            {RISKS.map((r) => (
              <option key={r}>{r}</option>
            ))}
          </select>
        </label>
        <label className="field">
          Scam type
          <select
            id="filter-type"
            aria-label="Scam type"
            value={filters.type ?? ""}
            onChange={(e) => set("type", e.target.value)}
          >
            <option value="">Any type</option>
            {TYPES.map((t) => (
              <option key={t}>{t}</option>
            ))}
          </select>
        </label>
        <label className="field">
          District
          <input
            id="filter-district"
            aria-label="District"
            placeholder="Any district"
            value={filters.district ?? ""}
            onChange={(e) => set("district", e.target.value)}
          />
        </label>
        <label className="field">
          From
          <input
            id="filter-from"
            type="date"
            value={filters.from ?? ""}
            onChange={(e) => set("from", e.target.value)}
          />
        </label>
        <label className="field">
          To
          <input
            id="filter-to"
            type="date"
            value={filters.to ?? ""}
            onChange={(e) => set("to", e.target.value)}
          />
        </label>
        <label className="field">
          Order
          <select
            id="ticket-order"
            aria-label="Order"
            value={sort}
            onChange={(e) => setSort(e.target.value as TicketSort)}
          >
            <option value="risk">Critical first</option>
            <option value="newest">Newest first</option>
          </select>
        </label>
        <span className="spacer" />
        {filtered ? (
          <button type="button" className="secondary" onClick={() => setFilters({})}>
            Clear filters
          </button>
        ) : null}
      </div>

      {error ? (
        <p className="alert" role="alert">
          <Alert size={18} /> Could not load tickets: {error}
        </p>
      ) : null}

      {tickets === null && !error ? (
        <div className="table-card" aria-busy="true">
          <div style={{ padding: 20, display: "grid", gap: 14 }}>
            <p className="muted" style={{ margin: 0 }}>
              Loading tickets…
            </p>
            {[0, 1, 2, 3].map((i) => (
              <div key={i} className="skeleton" />
            ))}
          </div>
        </div>
      ) : null}

      {tickets && tickets.length === 0 ? (
        <div className="state">
          <span className="state-icon">
            <InboxIcon size={24} />
          </span>
          <h3>{filtered ? "No tickets match these filters" : "No tickets yet"}</h3>
          <p>
            {filtered
              ? "Try clearing a filter to see more tickets."
              : "When a citizen sends a complaint from the CheckWise app, it appears here within 10 seconds."}
          </p>
        </div>
      ) : null}

      {tickets && tickets.length > 0 ? (
        <div className="table-card">
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Reference</th>
                  <th>Risk</th>
                  <th>Type</th>
                  <th>Departments</th>
                  <th>Status</th>
                  <th className="num">Lost (LKR)</th>
                  <th>District</th>
                  <th className="num">Received</th>
                </tr>
              </thead>
              <tbody>
                {tickets.map((t) => (
                  <tr
                    key={t.id}
                    className="clickable"
                    onClick={(e) => {
                      if ((e.target as HTMLElement).closest("a")) return;
                      navigate(`/tickets/${t.id}`);
                    }}
                  >
                    <td>
                      <Link className="ref mono" to={`/tickets/${t.id}`}>
                        {t.ref_no}
                      </Link>
                      {t.not_judged_scam ? (
                        <span className="sub">Not judged a scam by the check</span>
                      ) : null}
                    </td>
                    <td>
                      <RiskTag risk={t.risk} />
                    </td>
                    <td>
                      <span className="chip">{t.scam_type ?? "Unknown"}</span>
                    </td>
                    <td>
                      {t.departments.map((d) => names[d] ?? d).join(", ")}
                      {t.departments.length > 1 ? (
                        <span className="sub">
                          Lead: {names[t.departments[0]] ?? t.departments[0]}
                        </span>
                      ) : null}
                    </td>
                    <td>
                      <StatusTag status={t.status} />
                    </td>
                    <td className="num">
                      {t.amount_lost === null ? "—" : t.amount_lost.toLocaleString()}
                    </td>
                    <td>{t.district ?? "—"}</td>
                    <td className="num" title={new Date(t.created_at).toLocaleString()}>
                      {received(t.age_hours)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="table-foot">
            {tickets.length} {tickets.length === 1 ? "ticket" : "tickets"} shown · click a row to
            open it
          </div>
        </div>
      ) : null}
    </section>
  );
}
