// The sign-in page shows a demo login only when the build settings give one (competition demo).
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SignInPage } from "./SignIn";

vi.mock("../lib/auth", () => ({
  AUTH_MODE: "firebase",
  signIn: async () => undefined,
  authErrorMessage: () => "Sign-in failed.",
}));

afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
});

const renderPage = () =>
  render(
    <MemoryRouter>
      <SignInPage />
    </MemoryRouter>,
  );

describe("demo account on the sign-in page", () => {
  it("shows nothing when no demo login is set", () => {
    vi.stubEnv("VITE_DEMO_EMAIL", "");
    vi.stubEnv("VITE_DEMO_PASSWORD", "");
    renderPage();
    expect(screen.queryByLabelText("Demo account")).toBeNull();
  });

  it("shows the email and the password when both are set", () => {
    vi.stubEnv("VITE_DEMO_EMAIL", "judge@demo.test");
    vi.stubEnv("VITE_DEMO_PASSWORD", "Demo-Pass-1");
    renderPage();
    const box = screen.getByLabelText("Demo account");
    expect(box.textContent).toContain("judge@demo.test");
    expect(box.textContent).toContain("Demo-Pass-1");
    expect(box.textContent).toContain("Test data only");
  });

  it("fills in the sign-in form with one click", () => {
    vi.stubEnv("VITE_DEMO_EMAIL", "judge@demo.test");
    vi.stubEnv("VITE_DEMO_PASSWORD", "Demo-Pass-1");
    renderPage();
    fireEvent.click(screen.getByRole("button", { name: "Fill in the demo account" }));
    expect((screen.getByLabelText("Email") as HTMLInputElement).value).toBe("judge@demo.test");
    expect((screen.getByLabelText("Password") as HTMLInputElement).value).toBe("Demo-Pass-1");
  });

  it("shows nothing when only one of the two is set", () => {
    vi.stubEnv("VITE_DEMO_EMAIL", "judge@demo.test");
    vi.stubEnv("VITE_DEMO_PASSWORD", "");
    renderPage();
    expect(screen.queryByLabelText("Demo account")).toBeNull();
  });
});
