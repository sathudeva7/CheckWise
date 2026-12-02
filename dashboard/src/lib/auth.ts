// Admin sign-in for the Authority Desk (spec 007 FR-025; research R9).
//
// Firebase email + password by default: the backend verifies the ID token and checks that the
// user is an active officer. With VITE_DESK_AUTH=dev (local only, never in production) the
// sign-in form takes a seeded officer uid and sends `Bearer dev:<uid>`.
// The web page never decides who may see a ticket: the backend does (FR-025).
import { type FirebaseApp, initializeApp } from "firebase/app";
import {
  type Auth,
  getAuth,
  onAuthStateChanged,
  signInWithEmailAndPassword,
  signOut as firebaseSignOut,
} from "firebase/auth";

export const AUTH_MODE: "dev" | "firebase" =
  import.meta.env.VITE_DESK_AUTH === "dev" ? "dev" : "firebase";

const DEV_KEY = "desk_dev_uid";
type Listener = (signedIn: boolean) => void;
const listeners = new Set<Listener>();

let firebaseAuth: Auth | null = null;
function auth(): Auth {
  if (!firebaseAuth) {
    const app: FirebaseApp = initializeApp({
      apiKey: import.meta.env.VITE_FIREBASE_API_KEY,
      authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
      projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID,
    });
    firebaseAuth = getAuth(app);
    onAuthStateChanged(firebaseAuth, (user) => notify(Boolean(user)));
  }
  return firebaseAuth;
}

function notify(signedIn: boolean): void {
  for (const l of listeners) l(signedIn);
}

function devUid(): string | null {
  try {
    return sessionStorage.getItem(DEV_KEY);
  } catch {
    return null;
  }
}

/** The bearer token for the backend, or null when signed out. */
export async function getToken(): Promise<string | null> {
  if (AUTH_MODE === "dev") {
    const uid = devUid();
    return uid ? `dev:${uid}` : null;
  }
  const user = auth().currentUser;
  return user ? user.getIdToken() : null;
}

export function isSignedIn(): boolean {
  return AUTH_MODE === "dev" ? devUid() !== null : auth().currentUser !== null;
}

/** Dev mode: `idOrEmail` is a seeded officer uid and the password is ignored. */
export async function signIn(idOrEmail: string, password: string): Promise<void> {
  if (AUTH_MODE === "dev") {
    sessionStorage.setItem(DEV_KEY, idOrEmail.trim());
    notify(true);
    return;
  }
  await signInWithEmailAndPassword(auth(), idOrEmail.trim(), password);
}

export async function signOut(): Promise<void> {
  if (AUTH_MODE === "dev") {
    try {
      sessionStorage.removeItem(DEV_KEY);
    } catch {
      // nothing stored
    }
    notify(false);
    return;
  }
  await firebaseSignOut(auth());
}

export function onAuthChange(listener: Listener): () => void {
  listeners.add(listener);
  if (AUTH_MODE === "firebase") auth();
  return () => listeners.delete(listener);
}
