import { useEffect, useState } from "react";
import { Bars } from "../components/Bars";
import { fetchDepartments, fetchStats } from "../lib/api";
import type { Department, Stats } from "../lib/types";

const pairs = (o: Record<string, number>, names: Record<string, string> = {}) =>
  Object.entries(o).map(([k, v]) => ({ name: names[k] ?? k, value: v }));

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

  if (error) return <p role="alert">Could not load the overview: {error}</p>;
  if (!stats) return <p>Loading overview…</p>;
  const names = Object.fromEntries(departments.map((d) => [d.code, d.name]));
  return (
    <section>
      <div className="page-head">
        <h2>Overview</h2>
        <span className="muted">Last 30 days · {stats.total} tickets</span>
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
          <ol>
            {stats.top_indicators.map((i) => (
              <li key={i.value}>
                <code>{i.value}</code> <span className="muted">{i.kind}</span> · {i.tickets} tickets
              </li>
            ))}
          </ol>
        </figure>
      </div>
    </section>
  );
}
