import { type FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AuthHero } from "../components/AuthHero";
import { DemoAccount } from "../components/DemoAccount";
import { Alert, Lock } from "../components/Icons";
import { PasswordField } from "../components/PasswordField";
import { AUTH_MODE, authErrorMessage, signIn } from "../lib/auth";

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
    } catch (err) {
      setError(authErrorMessage(err, "sign-in"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="signin-wrap">
      <AuthHero />
      <section className="signin-panel">
        <form className="signin" onSubmit={(e) => void submit(e)}>
          <div>
            <h2>Sign in</h2>
            <p className="muted">For Authority Desk officers only.</p>
          </div>
          {AUTH_MODE === "firebase" ? (
            <DemoAccount
              onUse={(email, pw) => {
                setId(email);
                setPassword(pw);
              }}
            />
          ) : null}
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
            <PasswordField
              id="signin-password"
              label="Password"
              value={password}
              onChange={setPassword}
              autoComplete="current-password"
            />
          ) : null}
          {error ? (
            <p className="alert" role="alert">
              <Alert size={18} /> {error}
            </p>
          ) : null}
          <button type="submit" disabled={busy}>
            <Lock size={16} /> {busy ? "Signing in…" : "Sign in"}
          </button>
          {AUTH_MODE === "firebase" ? (
            <p className="switch">
              New here? <Link to="/signup">Create an account</Link>
            </p>
          ) : null}
          <p className="fineprint">
            A demo portal built for DevFest AI Kasthiram. It plays the authorities' role for the
            competition and is not a government system.
          </p>
        </form>
      </section>
    </div>
  );
}
