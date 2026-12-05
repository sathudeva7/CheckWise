// "My reports" (spec 007 FR-035): which reports changed since the user last opened them.
// Only the reference and the citizen status are kept on the phone, never the statement.
import type { MyReport } from './api';

/** Reference -> the status the user saw when they last opened that report. */
export type SeenReports = Record<string, MyReport['status']>;

/** A report is "Updated" when its status moved past what the user last saw (Received if never opened). */
export function hasUpdate(report: Pick<MyReport, 'ref_no' | 'status'>, seen: SeenReports): boolean {
  return report.status !== (seen[report.ref_no] ?? 'received');
}

/** Remember the status shown; drops references the server no longer lists. */
export function markSeen(
  seen: SeenReports,
  report: Pick<MyReport, 'ref_no' | 'status'>,
  listed: string[] = Object.keys(seen)
): SeenReports {
  const keep = new Set([...listed, report.ref_no]);
  const next: SeenReports = {};
  for (const [ref, status] of Object.entries(seen)) if (keep.has(ref)) next[ref] = status;
  next[report.ref_no] = report.status;
  return next;
}
