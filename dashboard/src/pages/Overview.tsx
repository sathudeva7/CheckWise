import { useEffect, useState } from "react";
import { Bars } from "../components/Bars";
import { Alert, Chart, Clock, Flag, Inbox } from "../components/Icons";
import { fetchDepartments, fetchStats } from "../lib/api";
import type { Department, Stats } from "../lib/types";

const pairs = (o: Record<string, number>, names: Record<string, string> = {}) =>
  Object.entries(o)
    .map(([k, v]) => ({ name: names[k] ?? k, value: v }))
    .sort((a, b) => b.value - a.value);

export function OverviewPage() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchStats()
      .then(setStats)
      .catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)));
    fetchDepartments()
      .then(setDepartments)
      .catch(() => setDepartments([]));
  }, []);

  if (error)
    return (
      <p className="alert" role="alert">
        <Alert size={18} /> Could not load the overview: {error}
      </p>
    );
  if (!stats)
    return (
      <div className="card" aria-busy="true">
        <p className="muted">Loading overview…</p>
        {[0, 1, 2].map((i) => (
          <div key={i} className="skeleton" />
        ))}
      </div>
    );

  const names = Object.fromEntries(departments.map((d) => [d.code, d.name]));
  const count = (s: string) => stats.by_status[s] ?? 0;
  return (
    <section>
      <div className="page-head">
        <div>
          <h2>Overview</h2>
          <p className="page-sub">Last 30 days · {stats.total} tickets</p>
        </div>
      </div>

      <div className="stats">
        <div className="stat">
          <span className="stat-icon">
            <Chart size={20} />
          </span>
          <span>
            <div className="stat-value">{stats.total}</div>
            <div className="stat-label">Tickets, last 30 days</div>
          </span>
        </div>
        <div className="stat">
          <span className="stat-icon info">
            <Inbox size={20} />
          </span>
          <span>
            <div className="stat-value">{count("New")}</div>
            <div className="stat-label">New</div>
          </span>
        </div>
        <div className="stat">
          <span className="stat-icon critical">
            <Clock size={20} />
          </span>
          <span>
            <div className="stat-value">{count("In review") + count("Action taken")}</div>
            <div className="stat-label">In progress</div>
          </span>
        </div>
        <div className="stat">
          <span className="stat-icon low">
            <Flag size={20} />
          </span>
          <span>
            <div className="stat-value">{count("Closed")}</div>
            <div className="stat-label">Closed</div>
          </span>
        </div>
      </div>

      <div className="grid-2">
        <Bars label="By status" data={pairs(stats.by_status)} />
        <Bars label="By department" data={pairs(stats.by_department, names)} />
        <Bars label="By scam type" data={pairs(stats.by_type)} />
        <Bars label="By district" data={pairs(stats.by_district)} />
        <Bars
          label="By day"
          data={stats.by_day
            .filter((d) => d.count > 0)
            .map((d) => ({ name: d.day, value: d.count }))}
        />
        <figure className="bars">
          <figcaption>Most reported links and numbers</figcaption>
          {stats.top_indicators.length === 0 ? <p className="muted">None yet.</p> : null}
          <ol className="toplist">
            {stats.top_indicators.map((i) => (
              <li key={i.value}>
                <code className="grow">{i.value}</code>
                <span className="chip">{i.kind}</span>
                <span className="tag">{i.tickets} tickets</span>
              </li>
            ))}
          </ol>
        </figure>
      </div>
    </section>
  );
}
