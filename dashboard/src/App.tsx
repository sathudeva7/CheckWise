import { type ReactNode, useEffect, useState } from "react";
import { BrowserRouter, NavLink, Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { DemoNotice } from "./components/DemoNotice";
import { fetchMe } from "./lib/api";
import { isSignedIn, onAuthChange, signOut } from "./lib/auth";
import type { Me } from "./lib/types";
import { InboxPage } from "./pages/Inbox";
import { OverviewPage } from "./pages/Overview";
import { SignInPage } from "./pages/SignIn";
import { TicketPage } from "./pages/Ticket";

/** The demo notice wraps every route, including sign-in (FR-023, SC-011). */
function Shell({ children, me }: { children: ReactNode; me: Me | null }) {
  const navigate = useNavigate();
  return (
    <div className="app">
      <DemoNotice />
      <header className="app-header">
        <h1>Authority Desk</h1>
        <span className="muted">Suraksha-Pay scam complaints</span>
        {me ? (
          <nav>
            <NavLink to="/" end>
              Tickets
            </NavLink>
            <NavLink to="/overview">Overview</NavLink>
            <span className="muted">{me.email}</span>
            <button
              type="button"
              className="link"
              onClick={() => void signOut().then(() => navigate("/signin"))}
            >
              Sign out
            </button>
          </nav>
        ) : null}
      </header>
      <main>{children}</main>
    </div>
  );
}

export function AppRoutes() {
  const [signedIn, setSignedIn] = useState(isSignedIn);
  const [me, setMe] = useState<Me | null>(null);
  const [denied, setDenied] = useState<string | null>(null);

  useEffect(() => onAuthChange(setSignedIn), []);
  useEffect(() => {
    if (!signedIn) return;
    fetchMe()
      .then((m) => {
        setMe(m);
        setDenied(null);
      })
      .catch((e: unknown) => setDenied(e instanceof Error ? e.message : String(e)));
  }, [signedIn]);

  const guard = (page: ReactNode) => {
    if (!signedIn) return <Navigate to="/signin" replace />;
    if (denied) return <p role="alert">You cannot use the Authority Desk: {denied}</p>;
    return page;
  };

  return (
    <Shell me={signedIn ? me : null}>
      <Routes>
        <Route path="/signin" element={<SignInPage />} />
        <Route path="/" element={guard(<InboxPage />)} />
        <Route path="/tickets/:id" element={guard(<TicketPage />)} />
        <Route path="/overview" element={guard(<OverviewPage />)} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Shell>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}
