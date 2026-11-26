import { InboxPage } from "./pages/InboxPage";

export function App() {
  return (
    <div className="app">
      <header className="app-header">
        <h1>Suraksha-Pay</h1>
        <span className="muted">Officer dashboard</span>
      </header>
      <main>
        <InboxPage />
      </main>
    </div>
  );
}
