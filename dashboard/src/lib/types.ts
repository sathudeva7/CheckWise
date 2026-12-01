// Mirrors backend/app/schemas/analysis.py and app/models/tables.py. Keep in sync.

export type Risk = "Low" | "Medium" | "High" | "Critical";

export type ScamType =
  "OTP" | "IMP" | "BNK" | "APK" | "JOB" | "INV" | "LOT" | "LOAN" | "ROM" | "SHOP" | "FAM" | "INS" | "OK";

export type CaseStatus = "New" | "Triaged" | "Referred" | "Closed";

export interface CaseSummary {
  id: number;
  ref_no: string;
  risk: Risk;
  scam_type: ScamType | null;
  status: CaseStatus;
  district: string | null;
  created_at: string;
  ai_summary: string | null;
}
