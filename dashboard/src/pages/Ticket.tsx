import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { RiskTag, StatusTag } from "../components/RiskTag";
import { Timeline } from "../components/Timeline";
import {
  ApiError,
  addNote,
  fetchDepartments,
  fetchIdentity,
  fetchTicket,
  updateTicket,
} from "../lib/api";
import type { CaseStatus, Department, Identity, Outcome, TicketDetail } from "../lib/types";
import { NEXT_STATUS } from "../lib/types";

const FOLLOWUP_LABELS: Record<string, string> = {
  opened_link: "Opened the link",
  shared_code: "Typed or shared a card number, password or code",
  installed_app: "Installed an app or file",
  sent_money: "Sent or lost money",
  used_bank_card: "Paid from a bank account or card",
};

const OUTCOMES: { value: Outcome; label: string }[] = [
  { value: "resolved", label: "Resolved" },
  { value: "not_actionable", label: "Not actionable" },
  { value: "duplicate", label: "Duplicate" },
];

export function TicketPage() {
  const { id } = useParams();
  const ticketId = Number(id);
  const [ticket, setTicket] = useState<TicketDetail | null>(null);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [identity, setIdentity] = useState<Identity | null>(null);
  const [note, setNote] = useState("");
  const [outcome, setOutcome] = useState<Outcome>("resolved");
  const [error, setError] = useState<string | null>(null);

  const show = useCallback(
    (e: unknown) => setError(e instanceof Error ? e.message : String(e)),
    [],
  );

  useEffect(() => {
    fetchTicket(ticketId).then(setTicket).catch(show);
    fetchDepartments()
      .then(setDepartments)
      .catch(() => setDepartments([]));
  }, [ticketId, show]);

  if (error && !ticket) return <p role="alert">Could not load the ticket: {error}</p>;
  if (!ticket) return <p>Loading ticket…</p>;

  const change = (body: { status?: CaseStatus; outcome?: Outcome; departments?: string[] }) => {
    setError(null);
    updateTicket(ticket.id, body).then(setTicket).catch(show);
  };

  const viewIdentity = () => {
    fetchIdentity(ticket.id)
      .then((i) => {
        setIdentity(i);
        return fetchTicket(ticket.id).then(setTicket);
      })
      .catch((e: unknown) => {
        if (e instanceof ApiError && e.status === 410)
          setError("The complainant deleted their details.");
        else show(e);
      });
  };

  const saveNote = () => {
    if (!note.trim()) return;
    addNote(ticket.id, note.trim())
      .then(() => {
        setNote("");
        return fetchTicket(ticket.id).then(setTicket);
      })
      .catch(show);
  };

  const codes = ticket.departments.map((d) => d.code);
  const toggleDept = (code: string) =>
    change({
      departments: codes.includes(code) ? codes.filter((c) => c !== code) : [...codes, code],
    });
  const makeLead = (code: string) =>
    change({ departments: [code, ...codes.filter((c) => c !== code)] });

  return (
    <article className="ticket">
      <p>
        <Link to="/">← All tickets</Link>
      </p>
      <header className="ticket-head">
        <h2>{ticket.ref_no}</h2>
        <RiskTag risk={ticket.risk} />
        <StatusTag status={ticket.status} />
        {ticket.outcome ? <span className="tag">{ticket.outcome.replace("_", " ")}</span> : null}
        {ticket.not_judged_scam ? (
          <span className="tag muted-tag">Not judged a scam by the check</span>
        ) : null}
      </header>
      {error ? <p role="alert">{error}</p> : null}

      <div className="grid">
        <div className="col">
          <section className="card">
            <h3>Complaint statement</h3>
            <p className="muted">
              {ticket.statement_source === "gemini"
                ? "Written with AI from the citizen's confirmed answers"
                : "Template statement"}{" "}
              · approved by the citizen{" "}
              {ticket.complaint_source === "form" ? "· basic form (AI unavailable)" : ""}
            </p>
            <p className="statement">{ticket.statement_en}</p>
            {ticket.statement_local ? (
              <details>
                <summary>Citizen's language ({ticket.lang})</summary>
                <p className="statement">{ticket.statement_local}</p>
              </details>
            ) : null}
          </section>

          <section className="card">
            <h3>Facts the citizen confirmed</h3>
            <dl className="facts">
              {ticket.fields.map((f) => (
                <div key={f.key}>
                  <dt>{f.label}</dt>
                  <dd>{f.value}</dd>
                </div>
              ))}
              {Object.entries(ticket.followups).map(([k, v]) => (
                <div key={k}>
                  <dt>{FOLLOWUP_LABELS[k] ?? k}</dt>
                  <dd>{v ? "Yes" : "No"}</dd>
                </div>
              ))}
            </dl>
            {ticket.skipped.length > 0 ? (
              <p className="muted">Skipped by the citizen: {ticket.skipped.join(", ")}</p>
            ) : null}
          </section>

          <section className="card">
            <h3>The message (masked)</h3>
            <p className="muted">
              {ticket.origin ?? "unknown"} ·{" "}
              {ticket.received_at ? new Date(ticket.received_at).toLocaleString() : ""}
            </p>
            <blockquote>{ticket.message_masked}</blockquote>
            {ticket.indicators.length > 0 ? (
              <ul className="indicators">
                {ticket.indicators.map((i) => (
                  <li key={i.value}>
                    <code>{i.value}</code> <span className="muted">({i.kind})</span>
                    {i.other_tickets > 0 ? (
                      <span className="tag">seen in {i.other_tickets} other tickets</span>
                    ) : null}
                  </li>
                ))}
              </ul>
            ) : null}
            {ticket.similar.length > 0 ? (
              <p>
                Similar tickets:{" "}
                {ticket.similar.map((s, i) => (
                  <span key={s.id}>
                    {i > 0 ? ", " : ""}
                    <Link to={`/tickets/${s.id}`}>{s.ref_no}</Link>
                  </span>
                ))}
              </p>
            ) : null}
          </section>

          <section className="card">
            <h3>Timeline</h3>
            <Timeline entries={ticket.timeline} />
          </section>
        </div>

        <aside className="col">
          <section className="card">
            <h3>{ticket.ai_summary_label}</h3>
            <p>{ticket.ai_summary ?? <span className="muted">No AI summary.</span>}</p>
          </section>

          <section className="card">
            <h3>Status</h3>
            <div className="actions">
              {NEXT_STATUS[ticket.status]
                .filter((s) => s !== "Closed")
                .map((s) => (
                  <button key={s} type="button" onClick={() => change({ status: s })}>
                    Mark {s.toLowerCase()}
                  </button>
                ))}
            </div>
            {ticket.status !== "Closed" ? (
              <div className="actions">
                <select
                  id="close-outcome"
                  aria-label="Outcome"
                  value={outcome}
                  onChange={(e) => setOutcome(e.target.value as Outcome)}
                >
                  {OUTCOMES.map((o) => (
                    <option key={o.value} value={o.value}>
                      {o.label}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  className="secondary"
                  onClick={() => change({ status: "Closed", outcome })}
                >
                  Close ticket
                </button>
              </div>
            ) : null}
          </section>

          <section className="card">
            <h3>Departments</h3>
            <ul className="depts">
              {departments.map((d) => (
                <li key={d.code}>
                  <label>
                    <input
                      type="checkbox"
                      checked={codes.includes(d.code)}
                      onChange={() => toggleDept(d.code)}
                    />{" "}
                    {d.name}
                  </label>
                  {codes[0] === d.code ? <span className="tag">lead</span> : null}
                  {codes.includes(d.code) && codes[0] !== d.code ? (
                    <button type="button" className="link" onClick={() => makeLead(d.code)}>
                      make lead
                    </button>
                  ) : null}
                </li>
              ))}
            </ul>
            {ticket.suggested_department ? (
              <p className="muted">AI suggestion (not applied): {ticket.suggested_department}</p>
            ) : null}
          </section>

          <section className="card">
            <h3>Complainant</h3>
            {identity ? (
              <dl className="facts">
                <div>
                  <dt>Name</dt>
                  <dd>{identity.name}</dd>
                </div>
                <div>
                  <dt>NIC</dt>
                  <dd>{identity.nic}</dd>
                </div>
                <div>
                  <dt>Phone</dt>
                  <dd>{identity.phone}</dd>
                </div>
                <div>
                  <dt>District</dt>
                  <dd>{identity.district}</dd>
                </div>
              </dl>
            ) : ticket.identity_available ? (
              <>
                <p className="muted">Shared with consent for this complaint. Viewing is logged.</p>
                <button type="button" className="secondary" onClick={viewIdentity}>
                  View details
                </button>
              </>
            ) : (
              <p className="muted">The complainant deleted their details.</p>
            )}
          </section>

          <section className="card">
            <h3>Internal note</h3>
            <textarea
              id="note"
              aria-label="Internal note"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              rows={3}
              maxLength={2000}
            />
            <button type="button" onClick={saveNote}>
              Add note
            </button>
            <p className="muted">Notes are internal. The citizen never sees them.</p>
          </section>
        </aside>
      </div>
    </article>
  );
}
