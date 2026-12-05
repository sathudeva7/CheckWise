import { type ReactNode, useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  Alert,
  ArrowLeft,
  Building,
  Flag,
  FileText,
  History,
  ListCheck,
  Lock,
  Message,
  Note,
  Spark,
} from "../components/Icons";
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

function CardHead({ icon, title, end }: { icon: ReactNode; title: ReactNode; end?: ReactNode }) {
  return (
    <div className="card-head">
      <span className="card-icon">{icon}</span>
      <h3>{title}</h3>
      {end ? <span className="end">{end}</span> : null}
    </div>
  );
}

const when = (iso: string | null) => (iso ? new Date(iso).toLocaleString() : "—");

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

  if (error && !ticket)
    return (
      <p className="alert" role="alert">
        <Alert size={18} /> Could not load the ticket: {error}
      </p>
    );
  if (!ticket)
    return (
      <div className="card" aria-busy="true">
        <p className="muted">Loading ticket…</p>
        {[0, 1, 2].map((i) => (
          <div key={i} className="skeleton" />
        ))}
      </div>
    );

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
      <Link className="back" to="/">
        <ArrowLeft size={16} /> All tickets
      </Link>

      <header className="ticket-hero">
        <div className="ticket-head">
          <h2 className="mono">{ticket.ref_no}</h2>
          <RiskTag risk={ticket.risk} />
          <StatusTag status={ticket.status} />
          {ticket.outcome ? (
            <span className="tag muted-tag">{ticket.outcome.replace("_", " ")}</span>
          ) : null}
          {ticket.not_judged_scam ? (
            <span className="tag muted-tag">Not judged a scam by the check</span>
          ) : null}
        </div>
        <dl className="meta">
          <div>
            <dt>Scam type</dt>
            <dd>{ticket.scam_type_label ?? ticket.scam_type ?? "Unknown"}</dd>
          </div>
          <div>
            <dt>Filed</dt>
            <dd>{when(ticket.created_at)}</dd>
          </div>
          <div>
            <dt>District</dt>
            <dd>{ticket.district ?? "—"}</dd>
          </div>
          <div>
            <dt>Lead department</dt>
            <dd>{ticket.departments[0]?.name ?? "—"}</dd>
          </div>
          {ticket.closed_at ? (
            <div>
              <dt>Closed</dt>
              <dd>{when(ticket.closed_at)}</dd>
            </div>
          ) : null}
        </dl>
      </header>

      {error ? (
        <p className="alert" role="alert" style={{ marginTop: 16 }}>
          <Alert size={18} /> {error}
        </p>
      ) : null}

      <div className="grid">
        <div className="col">
          <section className="card">
            <CardHead icon={<FileText size={16} />} title="Complaint statement" />
            <p className="hint">
              {ticket.statement_source === "gemini"
                ? "Written with AI from the citizen's confirmed answers"
                : "Template statement"}{" "}
              · approved by the citizen
              {ticket.complaint_source === "form" ? " · basic form (AI unavailable)" : ""}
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
            <CardHead icon={<ListCheck size={16} />} title="Facts the citizen confirmed" />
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
                  <dd className={v ? "yes" : undefined}>{v ? "Yes" : "No"}</dd>
                </div>
              ))}
            </dl>
            {ticket.skipped.length > 0 ? (
              <p className="hint">Skipped by the citizen: {ticket.skipped.join(", ")}</p>
            ) : null}
          </section>

          <section className="card">
            <CardHead
              icon={<Message size={16} />}
              title="The message (masked)"
              end={
                <span className="muted" style={{ fontSize: "0.82rem" }}>
                  {ticket.origin ?? "unknown"} · {when(ticket.received_at)}
                </span>
              }
            />
            <blockquote className="message">{ticket.message_masked}</blockquote>
            {ticket.indicators.length > 0 ? (
              <ul className="indicators">
                {ticket.indicators.map((i) => (
                  <li key={i.value}>
                    <code>{i.value}</code>
                    <span className="chip">{i.kind}</span>
                    {i.other_tickets > 0 ? (
                      <span className="tag risk-high">
                        Seen in {i.other_tickets} other{" "}
                        {i.other_tickets === 1 ? "ticket" : "tickets"}
                      </span>
                    ) : null}
                  </li>
                ))}
              </ul>
            ) : null}
            {ticket.similar.length > 0 ? (
              <div className="chips">
                <span className="hint">Similar tickets:</span>
                {ticket.similar.map((s) => (
                  <Link key={s.id} className="chip mono" to={`/tickets/${s.id}`}>
                    {s.ref_no}
                  </Link>
                ))}
              </div>
            ) : null}
          </section>

          <section className="card">
            <CardHead icon={<History size={16} />} title="Timeline" />
            <Timeline entries={ticket.timeline} />
          </section>
        </div>

        <aside className="col">
          <section className="card ai">
            <CardHead
              icon={<Spark size={16} />}
              title={ticket.ai_summary_label}
              end={<span className="ai-badge">AI</span>}
            />
            <p>{ticket.ai_summary ?? <span className="muted">No AI summary.</span>}</p>
          </section>

          <section className="card">
            <CardHead
              icon={<Flag size={16} />}
              title="Status"
              end={<StatusTag status={ticket.status} />}
            />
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
            <CardHead icon={<Building size={16} />} title="Departments" />
            <ul className="depts">
              {departments.map((d) => (
                <li key={d.code} className={codes.includes(d.code) ? "on" : undefined}>
                  <label>
                    <input
                      type="checkbox"
                      checked={codes.includes(d.code)}
                      onChange={() => toggleDept(d.code)}
                    />
                    {d.name}
                  </label>
                  {codes[0] === d.code ? <span className="tag">Lead</span> : null}
                  {codes.includes(d.code) && codes[0] !== d.code ? (
                    <button type="button" className="link" onClick={() => makeLead(d.code)}>
                      Make lead
                    </button>
                  ) : null}
                </li>
              ))}
            </ul>
            {ticket.suggested_department ? (
              <p className="hint">AI suggestion (not applied): {ticket.suggested_department}</p>
            ) : null}
          </section>

          <section className="card">
            <CardHead icon={<Lock size={16} />} title="Complainant" />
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
                <p className="hint">Shared with consent for this complaint. Viewing is logged.</p>
                <button type="button" className="secondary" onClick={viewIdentity}>
                  <Lock size={16} /> View details
                </button>
              </>
            ) : (
              <p className="hint">The complainant deleted their details.</p>
            )}
          </section>

          <section className="card">
            <CardHead icon={<Note size={16} />} title="Internal note" />
            <textarea
              id="note"
              aria-label="Internal note"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              rows={3}
              maxLength={2000}
              placeholder="Write a note for other officers…"
            />
            <button type="button" onClick={saveNote}>
              Add note
            </button>
            <p className="hint">Notes are internal. The citizen never sees them.</p>
          </section>
        </aside>
      </div>
    </article>
  );
}
