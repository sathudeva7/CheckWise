import { type FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AUTH_MODE, signIn } from "../lib/auth";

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
    <form className="card signin" onSubmit={(e) => void submit(e)}>
      <h2>Sign in</h2>
      <p className="muted">For Authority Desk officers only.</p>
      <label>
        {AUTH_MODE === "dev" ? "Officer id (development)" : "Email"}
        <input
          id="signin-id"
          value={id}
          onChange={(e) => setId(e.target.value)}
          type={AUTH_MODE === "dev" ? "text" : "email"}
          autoComplete="username"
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
      {error ? <p role="alert">{error}</p> : null}
      <button type="submit" disabled={busy}>
        {busy ? "Signing in…" : "Sign in"}
      </button>
    </form>
  );
}
