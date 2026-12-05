import type { TimelineEntry } from "../lib/types";

const LABELS: Record<string, string> = {
  submitted: "Complaint submitted by the citizen",
  status_changed: "Status changed",
  note_added: "Internal note",
  departments_changed: "Departments changed",
  closed: "Closed",
  identity_viewed: "Complainant details viewed",
  identity_deleted_by_user: "The complainant deleted their details",
  ai_summary_added: "AI summary added",
};

export function Timeline({ entries }: { entries: TimelineEntry[] }) {
  return (
    <ol className="timeline">
      {entries.map((e, i) => (
        <li key={i}>
          <div className="timeline-head">
            <strong>{LABELS[e.action] ?? e.action}</strong>
            <span className="timeline-meta">
              {new Date(e.at).toLocaleString()} · {e.actor}
            </span>
          </div>
          {e.note ? <div className="timeline-note">{e.note}</div> : null}
        </li>
      ))}
    </ol>
  );
}
