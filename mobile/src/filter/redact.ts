// Masking on the phone before a message is sent (spec 003 FR-005; constitution V).
// The same patterns and steps as backend/app/pipeline/redact.py; the server masks again.
// The patterns come from patterns.ts; filter.test.ts checks every sample against Python.
import patterns from './patterns.ts';

type Source = { source: string; flags: string };
const R = patterns.redact as Record<
  'card' | 'card_layout' | 'nic' | 'secret_before' | 'secret_after' | 'password',
  Source
>;
const rx = (s: Source) => new RegExp(s.source, s.flags + 'g');

const CARD = rx(R.card);
// redact.py uses `fullmatch`: the whole candidate must be written in a card layout.
const CARD_LAYOUT = new RegExp(`^(?:${R.card_layout.source})$`, R.card_layout.flags);
const NIC = rx(R.nic);
const SECRET_BEFORE = rx(R.secret_before);
const SECRET_AFTER = rx(R.secret_after);
const PASSWORD = rx(R.password);

function luhnOk(digits: string): boolean {
  let total = 0;
  for (let i = 0; i < digits.length; i++) {
    let n = Number(digits[digits.length - 1 - i]);
    if (i % 2 === 1) {
      n *= 2;
      if (n > 9) n -= 9;
    }
    total += n;
  }
  return total % 10 === 0;
}

/** Same check as redact.py `_nic_day_ok`: day of year 001-366, or 501-866 for women. */
function nicDayOk(nic: string): boolean {
  const digits = nic.replace(/\D/g, '');
  const day = Number(digits.length === 9 ? digits.slice(2, 5) : digits.slice(4, 7));
  return (day >= 1 && day <= 366) || (day >= 501 && day <= 866);
}

function secretLabel(word: string): string {
  const w = word.toLowerCase();
  if (w.includes('pin') || w.includes('රහස්')) return '[PIN REDACTED]';
  if (w.includes('cvv') || w.includes('cvc')) return '[CVV REDACTED]';
  return '[OTP REDACTED]';
}

type Groups = Record<string, string>;
const groupsOf = (args: unknown[]): Groups => args[args.length - 1] as Groups;

/** Masks OTPs, PINs, CVVs, passwords, full card numbers and NIC numbers (keeps the last 4 digits of a card or NIC). */
export function mask(text: string): string {
  let out = text.replace(CARD, (m) => {
    const digits = m.replace(/\D/g, '');
    // A valid card, or a number written like one (redact.py `mask_card`); else maybe an account.
    return luhnOk(digits) || CARD_LAYOUT.test(m) ? `[CARD ••••${digits.slice(-4)}]` : m;
  });
  out = out.replace(NIC, (m) => (nicDayOk(m) ? `[NIC ••••${m.replace(/\D/g, '').slice(-4)}]` : m));
  out = out.replace(SECRET_BEFORE, (...args: unknown[]) => {
    const g = groupsOf(args);
    return `${g.word}${g.gap}${secretLabel(g.word)}`;
  });
  out = out.replace(SECRET_AFTER, (...args: unknown[]) => {
    const g = groupsOf(args);
    return `${secretLabel(g.word)}${g.gap}${g.word}`;
  });
  out = out.replace(PASSWORD, (...args: unknown[]) => `${groupsOf(args).word}: [PASSWORD REDACTED]`);
  return out;
}
