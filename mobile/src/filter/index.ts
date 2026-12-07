// The on-device filter (spec 003 FR-001, FR-002): does a message need a check at all?
// The patterns come from the server (backend/app/pipeline/device_filter.py), exported to
// patterns.ts; never edit them here. A message with no hit stays on the phone.
import patterns from './patterns.ts';

type Source = { source: string; flags: string };

type Exported = { id: string; all: Source[]; none: Source[] };

const compile = (s: Source): RegExp => new RegExp(s.source, s.flags);

// `none` holds a rule's exceptions (for example "do not share" in a genuine bank message): the
// pattern hits only when everything in `all` matches and nothing in `none` does, as on the server.
const FILTER: { id: string; all: RegExp[]; none: RegExp[] }[] = (patterns.filter as Exported[]).map((p) => ({
  id: p.id,
  all: p.all.map(compile),
  none: p.none.map(compile),
}));

/** Ids of the patterns that match (sent to the server as `device_hits`); empty = keep back. */
export function filterHits(text: string): string[] {
  return FILTER.filter((p) => p.all.every((rx) => rx.test(text)) && !p.none.some((rx) => rx.test(text))).map(
    (p) => p.id,
  );
}

export function needsCheck(text: string): boolean {
  return filterHits(text).length > 0;
}
