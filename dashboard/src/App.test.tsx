// Spec 007 SC-011: every Authority Desk page shows the demo-portal notice, signed in or not.
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "./App";
import { DEMO_NOTICE } from "./components/DemoNotice";

vi.mock("./lib/auth", () => ({
  AUTH_MODE: "dev",
  isSignedIn: () => signedIn,
  onAuthChange: () => () => undefined,
  signIn: async () => undefined,
  signOut: async () => undefined,
  signUp: async () => undefined,
  authErrorMessage: () => "failed",
  getToken: async () => (signedIn ? "dev:test" : null),
}));

let signedIn = false;

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(
      async () =>
        new Response(JSON.stringify({ email: "admin@desk.test", role: "admin", items: [] }), {
          status: 200,
        }),
    ),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("demo notice", () => {
  for (const [path, who] of [
    ["/signin", false],
    ["/signup", false],
    ["/", true],
    ["/tickets/1", true],
    ["/overview", true],
    ["/", false],
  ] as const) {
    it(`is shown on ${path} (${who ? "signed in" : "signed out"})`, () => {
      signedIn = who;
      render(
        <MemoryRouter initialEntries={[path]}>
          <AppRoutes />
        </MemoryRouter>,
      );
      expect(screen.getByText(DEMO_NOTICE)).toBeTruthy();
    });
  }
});
