// What to do once the user says they acted. The server sends one plan for every combination of
// "yes" answers (backend/app/pipeline/playbooks.py); the app only looks the plan up. It never
// writes, joins or reorders steps, so the bank call stays first whenever the server put it first.
// Pure TypeScript with no React Native imports, so it is tested with Node (`pnpm test`).

export type PlanAction = 'call_bank' | 'report';

export type PlanStep = { key: string; title: string; body: string; action: PlanAction | null };

export type Plan = {
  /** The "yes" answers this plan is for. */
  when: string[];
  urgent: boolean;
  title: string;
  sub: string;
  steps: PlanStep[];
};

export type Playbook = {
  /** Label of the button that opens the steps. */
  open: string;
  plans: Plan[];
};

/** The emergency buttons on a verdict without follow-up questions. */
export type ActedButton = 'clicked' | 'shared' | 'paid';

const BUTTON_ANSWER: Record<ActedButton, string> = {
  clicked: 'opened_link',
  shared: 'shared_code',
  paid: 'sent_money',
};

function isStep(v: unknown): v is PlanStep {
  if (typeof v !== 'object' || v === null) return false;
  const s = v as Record<string, unknown>;
  return (
    typeof s.key === 'string' &&
    typeof s.title === 'string' &&
    typeof s.body === 'string' &&
    (s.action === null || s.action === 'call_bank' || s.action === 'report')
  );
}

function isPlan(v: unknown): v is Plan {
  if (typeof v !== 'object' || v === null) return false;
  const p = v as Record<string, unknown>;
  return (
    Array.isArray(p.when) &&
    p.when.every((k) => typeof k === 'string') &&
    typeof p.urgent === 'boolean' &&
    typeof p.title === 'string' &&
    typeof p.sub === 'string' &&
    Array.isArray(p.steps) &&
    p.steps.length > 0 &&
    p.steps.every(isStep)
  );
}

/**
 * The plan for what the user said they did, or null: the screen then shows its general steps.
 * `answers` are the follow-up answers; `button` is the emergency button tapped, if any.
 * A plan is used only when it matches the "yes" answers exactly, so a step is never shown for
 * something the user did not say.
 */
export function planFor(
  playbook: unknown,
  answers: Record<string, boolean>,
  button: ActedButton | null,
): Plan | null {
  if (typeof playbook !== 'object' || playbook === null) return null;
  const plans = (playbook as Record<string, unknown>).plans;
  if (!Array.isArray(plans)) return null;
  const known = new Set<string>();
  for (const p of plans) if (isPlan(p)) for (const k of p.when) known.add(k);

  const said = new Set(Object.keys(answers).filter((k) => answers[k] === true && known.has(k)));
  if (button && known.has(BUTTON_ANSWER[button])) said.add(BUTTON_ANSWER[button]);
  if (said.size === 0) return null;

  for (const p of plans) {
    if (isPlan(p) && p.when.length === said.size && p.when.every((k) => said.has(k))) return p;
  }
  return null;
}

/** The label of the button that opens the steps, or null when the server sent none. */
export function openLabel(playbook: unknown): string | null {
  if (typeof playbook !== 'object' || playbook === null) return null;
  const open = (playbook as Record<string, unknown>).open;
  return typeof open === 'string' && open ? open : null;
}

/**
 * Which emergency button the follow-up answers stand for, or null. Only an answer the user gave
 * counts: paying by card alone is not "I shared a code".
 */
export function buttonFor(answers: Record<string, boolean>): ActedButton | null {
  if (answers.sent_money === true) return 'paid';
  if (answers.shared_code === true) return 'shared';
  if (answers.opened_link === true) return 'clicked';
  return null;
}
