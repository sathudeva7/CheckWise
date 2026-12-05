import { type ReactNode, useEffect, useState } from "react";
import { BrowserRouter, NavLink, Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { Brand } from "./components/Brand";
import { DemoNotice } from "./components/DemoNotice";
import { Alert, Chart, Inbox, LogOut } from "./components/Icons";
import { ThemeSwitch } from "./components/ThemeSwitch";
import { fetchMe } from "./lib/api";
import { isSignedIn, onAuthChange, signOut } from "./lib/auth";
import type { Me } from "./lib/types";
import { InboxPage } from "./pages/Inbox";
import { OverviewPage } from "./pages/Overview";
import { SignInPage } from "./pages/SignIn";
import { SignUpPage } from "./pages/SignUp";
import { TicketPage } from "./pages/Ticket";

function Sidebar({ me }: { me: Me }) {
  const navigate = useNavigate();
  return (
    <aside className="sidebar">
      <Brand />
      <nav className="side-nav" aria-label="Main">
        <span className="side-label">Workspace</span>
        <NavLink to="/" end>
          <Inbox /> Tickets
        </NavLink>
        <NavLink to="/overview">
          <Chart /> Overview
        </NavLink>
      </nav>
      <ThemeSwitch />
      <div className="side-foot">
        <span className="avatar" aria-hidden="true">
          {me.email.slice(0, 1).toUpperCase()}
        </span>
        <span className="who">
          <span className="who-email" title={me.email}>
            {me.email}
          </span>
          <span className="who-role">Desk admin</span>
        </span>
        <button
          type="button"
          className="icon-btn"
          aria-label="Sign out"
          title="Sign out"
          onClick={() => void signOut().then(() => navigate("/signin"))}
        >
          <LogOut />
        </button>
      </div>
    </aside>
  );
}

/** The demo notice wraps every route, including sign-in (FR-023, SC-011). */
function Shell({ children, me }: { children: ReactNode; me: Me | null }) {
  return (
    <div className="app">
      <DemoNotice />
      <div className={me ? "layout" : "layout bare"}>
        {me ? <Sidebar me={me} /> : null}
        <main className={me ? "content" : undefined}>
          {me ? <div className="content-inner">{children}</div> : children}
        </main>
      </div>
    </div>
  );
}

function Denied({ reason }: { reason: string }) {
  return (
    <div className="content">
      <div className="state" role="alert">
        <span className="state-icon">
          <Alert size={24} />
        </span>
        <h3>You cannot use the Authority Desk</h3>
        <p>{reason}</p>
      </div>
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
    if (denied) return <Denied reason={denied} />;
    return page;
  };

  return (
    <Shell me={signedIn ? me : null}>
      <Routes>
        <Route path="/signin" element={<SignInPage />} />
        <Route path="/signup" element={<SignUpPage />} />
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
