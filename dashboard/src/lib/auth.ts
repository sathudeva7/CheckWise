// Officer sign-in with Firebase Authentication (roles + MFA). Not wired up yet.
//
// To build: create the Firebase project (run the setup wizard in README), `pnpm add firebase`,
// initialise the app from VITE_FIREBASE_* env vars, and gate the dashboard behind sign-in.
// Bank officers must only ever see their own bank's cases; the backend enforces that, not the UI.
export {};
