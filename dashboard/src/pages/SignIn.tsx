import { type FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Brand } from "../components/Brand";
import { Alert, Eye, Lock, Spark } from "../components/Icons";
import { AUTH_MODE, signIn } from "../lib/auth";

const FEATURES = [
  {
    icon: <Alert size={16} />,
    title: "Critical first",
    text: "Complaints where money or a code was already lost rise to the top of the inbox.",
  },
  {
    icon: <Spark size={16} />,
    title: "AI summaries, clearly labelled",
    text: "Every summary is marked as AI. The citizen's approved statement is always shown in full.",
  },
  {
    icon: <Eye size={16} />,
    title: "Identity viewing is logged",
    text: "Names, NIC and phone numbers stay hidden until an officer asks, and every view is recorded.",
  },
];

export function SignInPage() {
  const navigate = useNavigate();
  const [id, setId] = useState(AUTH_MODE === "dev" ? "dev-admin-1" : "");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await signIn(id, password);
      navigate("/");
    } catch {
      setError("Sign-in failed. Check your email and password.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="signin-wrap">
      <section className="signin-hero">
        <Brand />
        <div>
          <h2>Every scam complaint, in one calm place.</h2>
          <p>
            Complaints filed by citizens in the Suraksha-Pay app arrive here with an approved
            statement, the masked message and the warning signs found.
          </p>
        </div>
        <ul className="features">
          {FEATURES.map((f) => (
            <li key={f.title}>
              <span className="f-icon">{f.icon}</span>
              <span>
                <strong>{f.title}</strong>
                {f.text}
              </span>
            </li>
          ))}
        </ul>
      </section>

      <section className="signin-panel">
        <form className="signin" onSubmit={(e) => void submit(e)}>
          <div>
            <h2>Sign in</h2>
            <p className="muted">For Authority Desk officers only.</p>
          </div>
          <label>
            {AUTH_MODE === "dev" ? "Officer id (development)" : "Email"}
            <input
              id="signin-id"
              value={id}
              onChange={(e) => setId(e.target.value)}
              type={AUTH_MODE === "dev" ? "text" : "email"}
              autoComplete="username"
              placeholder={AUTH_MODE === "dev" ? "" : "you@example.com"}
              required
            />
          </label>
          {AUTH_MODE === "firebase" ? (
            <label>
              Password
              <input
                id="signin-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                type="password"
                autoComplete="current-password"
                required
              />
            </label>
          ) : null}
          {error ? (
            <p className="alert" role="alert">
              <Alert size={18} /> {error}
            </p>
          ) : null}
          <button type="submit" disabled={busy}>
            <Lock size={16} /> {busy ? "Signing in…" : "Sign in"}
          </button>
          <p className="fineprint">
            A demo portal built for DevFest AI Kasthiram. It plays the authorities' role for the
            competition and is not a government system.
          </p>
        </form>
      </section>
    </div>
  );
}
