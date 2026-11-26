import { useEffect, useState } from "react";
import { fetchCases } from "../lib/api";
import type { CaseSummary } from "../lib/types";

// Case inbox. To build: filters for risk, type, language, district and status;
// row click opens the case detail page.
export function InboxPage() {
  const [cases, setCases] = useState<CaseSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchCases()
      .then(setCases)
      .catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)));
  }, []);

  if (error) return <p role="alert">Could not load cases: {error}</p>;
  if (cases === null) return <p>Loading cases…</p>;
  if (cases.length === 0) return <p className="muted">No cases yet.</p>;

  return (
    <table>
      <thead>
        <tr>
          <th>Reference</th>
          <th>Risk</th>
          <th>Type</th>
          <th>Status</th>
          <th>District</th>
          <th>Received</th>
        </tr>
      </thead>
      <tbody>
        {cases.map((c) => (
          <tr key={c.id}>
            <td>{c.ref_no}</td>
            <td>{c.risk}</td>
            <td>{c.scam_type ?? "Unknown"}</td>
            <td>{c.status}</td>
            <td>{c.district ?? "—"}</td>
            <td>{new Date(c.created_at).toLocaleString()}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
