import { useState } from "react";
import { Info } from "./Icons";

/**
 * The demo login for the competition, shown on the sign-in page so a judge can try the desk.
 * It comes from build settings (VITE_DEMO_EMAIL and VITE_DEMO_PASSWORD), not from the code, so it
 * is not in Git. When either is empty nothing is shown. It is read on every call so tests can
 * change it.
 */
export function demoAccount(): { email: string; password: string } | null {
  const email = String(import.meta.env.VITE_DEMO_EMAIL ?? "").trim();
  const password = String(import.meta.env.VITE_DEMO_PASSWORD ?? "");
  return email && password ? { email, password } : null;
}

function CopyButton({ text, label }: { text: string; label: string }) {
  const [copied, setCopied] = useState(false);
  const copy = () => {
    void navigator.clipboard
      ?.writeText(text)
      .then(() => {
        setCopied(true);
        setTimeout(() => setCopied(false), 1500);
      })
      .catch(() => undefined);
  };
  return (
    <button type="button" className="secondary small" aria-label={`Copy ${label}`} onClick={copy}>
      {copied ? "Copied" : "Copy"}
    </button>
  );
}

export function DemoAccount({ onUse }: { onUse: (email: string, password: string) => void }) {
  const account = demoAccount();
  if (!account) return null;
  return (
    <aside className="demo-box" aria-label="Demo account">
      <div className="demo-box-head">
        <Info size={16} /> <strong>Demo account</strong>
        <span className="muted"> · for the competition</span>
      </div>
      <dl className="demo-creds">
        <div>
          <dt>Email</dt>
          <dd className="mono">{account.email}</dd>
          <CopyButton text={account.email} label="email" />
        </div>
        <div>
          <dt>Password</dt>
          <dd className="mono">{account.password}</dd>
          <CopyButton text={account.password} label="password" />
        </div>
      </dl>
      <button
        type="button"
        className="secondary"
        onClick={() => onUse(account.email, account.password)}
      >
        Fill in the demo account
      </button>
      <p className="fineprint">Test data only. Do not enter real names, NIC or phone numbers.</p>
    </aside>
  );
}
