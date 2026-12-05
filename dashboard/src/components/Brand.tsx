import { Logo } from "./Icons";

/** The desk's own name and mark. No government emblem, flag or seal (FR-023). */
export function Brand() {
  return (
    <div className="brand">
      <span className="brand-mark">
        <Logo />
      </span>
      <span>
        <span className="brand-name">Authority Desk</span>
        <br />
        <span className="brand-sub">Suraksha-Pay scam complaints</span>
      </span>
    </div>
  );
}
