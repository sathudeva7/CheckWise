import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { RiskTag, StatusTag } from "../components/RiskTag";
import { fetchDepartments, fetchTickets } from "../lib/api";
import type { Department, TicketFilters, TicketSummary } from "../lib/types";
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

function age(hours: number): string {
  if (hours < 1) return "under 1 h";
  if (hours < 48) return `${hours} h`;
  return `${Math.floor(hours / 24)} d`;
}

export function InboxPage() {
  const [filters, setFilters] = useState<TicketFilters>({});
  const [tickets, setTickets] = useState<TicketSummary[] | null>(null);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    fetchTickets(filters)
      .then((page) => {
        setTickets(page.items);
        setError(null);
      })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)));
  }, [filters]);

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

  return (
    <section>
      <div className="page-head">
        <h2>Tickets</h2>
        <span className="muted">Every department · Critical first · updates every 10 seconds</span>
      </div>
      <div className="filters">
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
        <input
          id="filter-district"
          aria-label="District"
          placeholder="District"
          value={filters.district ?? ""}
          onChange={(e) => set("district", e.target.value)}
        />
        <label className="inline">
          From{" "}
          <input
            id="filter-from"
            type="date"
            value={filters.from ?? ""}
            onChange={(e) => set("from", e.target.value)}
          />
        </label>
        <label className="inline">
          To{" "}
          <input
            id="filter-to"
            type="date"
            value={filters.to ?? ""}
            onChange={(e) => set("to", e.target.value)}
          />
        </label>
      </div>

      {error ? <p role="alert">Could not load tickets: {error}</p> : null}
      {tickets === null && !error ? <p>Loading tickets…</p> : null}
      {tickets && tickets.length === 0 ? <p className="muted">No tickets match.</p> : null}
      {tickets && tickets.length > 0 ? (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Reference</th>
                <th>Risk</th>
                <th>Type</th>
                <th>Departments</th>
                <th>Status</th>
                <th>Lost (LKR)</th>
                <th>District</th>
                <th>Age</th>
              </tr>
            </thead>
            <tbody>
              {tickets.map((t) => (
                <tr key={t.id}>
                  <td>
                    <Link to={`/tickets/${t.id}`}>{t.ref_no}</Link>
                    {t.not_judged_scam ? (
                      <span className="tag muted-tag">not judged a scam</span>
                    ) : null}
                  </td>
                  <td>
                    <RiskTag risk={t.risk} />
                  </td>
                  <td>{t.scam_type ?? "Unknown"}</td>
                  <td>{t.departments.map((d) => names[d] ?? d).join(", ")}</td>
                  <td>
                    <StatusTag status={t.status} />
                  </td>
                  <td className="num">
                    {t.amount_lost === null ? "—" : t.amount_lost.toLocaleString()}
                  </td>
                  <td>{t.district ?? "—"}</td>
                  <td className="num">{age(t.age_hours)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </section>
  );
}
