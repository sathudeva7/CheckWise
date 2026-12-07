// Mirrors backend/app/api/desk.py (spec 007 contracts/desk-api.md) and app/schemas. Keep in sync.

export type Risk = "Low" | "Medium" | "High" | "Critical";

export type ScamType =
  | "OTP"
  | "IMP"
  | "BNK"
  | "APK"
  | "JOB"
  | "INV"
  | "LOT"
  | "LOAN"
  | "ROM"
  | "SHOP"
  | "FAM"
  | "INS"
  | "OK";

export type CaseStatus = "New" | "In review" | "Action taken" | "Closed";

export type Outcome = "resolved" | "not_actionable" | "duplicate";

export const STATUSES: CaseStatus[] = ["New", "In review", "Action taken", "Closed"];
export const RISKS: Risk[] = ["Critical", "High", "Medium", "Low"];

/** Allowed status moves (data-model.md cases.status); the backend enforces them. */
export const NEXT_STATUS: Record<CaseStatus, CaseStatus[]> = {
  New: ["In review", "Closed"],
  "In review": ["Action taken", "Closed"],
  "Action taken": ["Closed"],
  Closed: [],
};

export interface Department {
  code: string;
  name: string;
  lead?: boolean;
}

export interface Me {
  email: string;
  role: "admin";
}

export interface TicketSummary {
  id: number;
  ref_no: string;
  risk: Risk | null;
  scam_type: ScamType | null;
  departments: string[];
  status: CaseStatus;
  district: string | null;
  amount_lost: number | null;
  created_at: string;
  age_hours: number;
  not_judged_scam: boolean;
  has_ai_summary: boolean;
}

export interface TicketPage {
  items: TicketSummary[];
  next_cursor: number | null;
}

export interface TimelineEntry {
  at: string;
  actor: string;
  action: string;
  note: string | null;
}

export interface TicketDetail {
  id: number;
  ref_no: string;
  risk: Risk | null;
  scam_type: ScamType | null;
  scam_type_label: string | null;
  status: CaseStatus;
  outcome: Outcome | null;
  departments: Department[];
  suggested_department: string | null;
  not_judged_scam: boolean;
  statement_en: string | null;
  statement_local: string | null;
  lang: string;
  statement_source: "gemini" | "template" | null;
  complaint_source: "helper" | "form";
  fields: { key: string; label: string; value: string; by: string | null }[];
  skipped: string[];
  followups: Record<string, boolean>;
  message_masked: string | null;
  origin: string | null;
  received_at: string | null;
  indicators: { kind: string; value: string; other_tickets: number }[];
  similar: { id: number; ref_no: string; shared: string }[];
  ai_summary: string | null;
  ai_summary_label: string;
  identity_available: boolean;
  identity_deleted: boolean;
  district: string | null;
  created_at: string;
  closed_at: string | null;
  timeline: TimelineEntry[];
}

export interface Identity {
  name: string;
  nic: string;
  phone: string;
  district: string;
  consent_at: string;
}

export interface Stats {
  total: number;
  by_status: Record<string, number>;
  by_department: Record<string, number>;
  by_type: Record<string, number>;
  by_day: { day: string; count: number }[];
  by_district: Record<string, number>;
  top_indicators: { kind: string; value: string; tickets: number }[];
}

export interface TicketFilters {
  department?: string;
  status?: string;
  risk?: string;
  type?: string;
  district?: string;
  from?: string;
  to?: string;
}

/** The inbox order (`sort` of GET /desk/tickets): by risk, or the latest ticket first. */
export type TicketSort = "risk" | "newest";
