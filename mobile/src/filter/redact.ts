// Masking on the phone before a message is sent (spec 003 FR-005; constitution V).
// The same patterns and steps as backend/app/pipeline/redact.py; the server masks again.
// The patterns come from patterns.ts; filter.test.ts checks every sample against Python.
import patterns from './patterns.ts';

type Source = { source: string; flags: string };
const R = patterns.redact as Record<'card' | 'secret_before' | 'secret_after' | 'password', Source>;
const rx = (s: Source) => new RegExp(s.source, s.flags + 'g');

const CARD = rx(R.card);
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

function secretLabel(word: string): string {
  const w = word.toLowerCase();
  if (w.includes('pin') || w.includes('රහස්')) return '[PIN REDACTED]';
  if (w.includes('cvv') || w.includes('cvc')) return '[CVV REDACTED]';
  return '[OTP REDACTED]';
}

type Groups = Record<string, string>;
const groupsOf = (args: unknown[]): Groups => args[args.length - 1] as Groups;

/** Masks OTPs, PINs, CVVs, passwords and full card numbers (keeps a card's last 4 digits). */
export function mask(text: string): string {
  let out = text.replace(CARD, (m) => {
    const digits = m.replace(/\D/g, '');
    return luhnOk(digits) ? `[CARD ••••${digits.slice(-4)}]` : m;
  });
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
