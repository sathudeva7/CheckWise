import type { CaseStatus, Risk } from "../lib/types";

export function RiskTag({ risk }: { risk: Risk | null }) {
  return (
    <span className={`tag risk-${(risk ?? "none").toLowerCase()}`}>
      <span className="dot" aria-hidden="true" />
      {risk ?? "Unknown"}
    </span>
  );
}

export function StatusTag({ status }: { status: CaseStatus }) {
  return <span className={`tag status-${status.toLowerCase().replace(" ", "-")}`}>{status}</span>;
}
