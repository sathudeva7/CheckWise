import { type FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AuthHero } from "../components/AuthHero";
import { Alert, Lock } from "../components/Icons";
import { AUTH_MODE, authErrorMessage, signUp } from "../lib/auth";

const MIN_PASSWORD = 6; // Firebase's own minimum

/** Create a desk account (competition demo). The backend decides whether it may use the desk. */
export function SignUpPage() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (password.length < MIN_PASSWORD) {
      setError(`Choose a password of at least ${MIN_PASSWORD} characters.`);
      return;
    }
    if (password !== confirm) {
      setError("The two passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      await signUp(email, password);
      navigate("/");
    } catch (err) {
      setError(authErrorMessage(err, "sign-up"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="signin-wrap">
      <AuthHero />
      <section className="signin-panel">
        <form className="signin" onSubmit={(e) => void submit(e)} noValidate>
          <div>
            <h2>Create an account</h2>
            <p className="muted">Open the Authority Desk demo with your email.</p>
          </div>
          {AUTH_MODE === "dev" ? (
            <p className="alert" role="alert">
              <Alert size={18} /> Sign-up needs Firebase. In development, sign in with a seeded
              officer id.
            </p>
          ) : (
            <>
              <label>
                Email
                <input
                  id="signup-email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  type="email"
                  autoComplete="email"
                  placeholder="you@example.com"
                  required
                />
              </label>
              <label>
                Password
                <input
                  id="signup-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  type="password"
                  autoComplete="new-password"
                  required
                />
              </label>
              <label>
                Confirm password
                <input
                  id="signup-confirm"
                  value={confirm}
                  onChange={(e) => setConfirm(e.target.value)}
                  type="password"
                  autoComplete="new-password"
                  required
                />
              </label>
              {error ? (
                <p className="alert" role="alert">
                  <Alert size={18} /> {error}
                </p>
              ) : null}
              <button type="submit" disabled={busy || !email}>
                <Lock size={16} /> {busy ? "Creating account…" : "Create account"}
              </button>
            </>
          )}
          <p className="switch">
            Already have an account? <Link to="/signin">Sign in</Link>
          </p>
          <p className="fineprint">
            A demo portal built for DevFest AI Kasthiram. It plays the authorities' role for the
            competition and is not a government system. Use test data only.
          </p>
        </form>
      </section>
    </div>
  );
}
