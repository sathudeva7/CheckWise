// The desk's sign-up page (competition demo): it checks the passwords before calling Firebase.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SignUpPage } from "./SignUp";

const signUp = vi.fn<(email: string, password: string) => Promise<void>>(async () => undefined);

vi.mock("../lib/auth", () => ({
  AUTH_MODE: "firebase",
  signUp: (email: string, password: string) => signUp(email, password),
  authErrorMessage: () => "Could not create the account. Please try again.",
}));

afterEach(() => {
  cleanup();
  signUp.mockClear();
});

function renderPage() {
  render(
    <MemoryRouter initialEntries={["/signup"]}>
      <Routes>
        <Route path="/signup" element={<SignUpPage />} />
        <Route path="/" element={<p>inbox</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

function fill(email: string, password: string, confirm: string) {
  fireEvent.change(screen.getByLabelText("Email"), { target: { value: email } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: password } });
  fireEvent.change(screen.getByLabelText("Confirm password"), { target: { value: confirm } });
  fireEvent.click(screen.getByRole("button", { name: /create account/i }));
}

describe("sign-up page", () => {
  it("refuses passwords that do not match, without calling Firebase", async () => {
    renderPage();
    fill("new@desk.test", "secret123", "secret124");
    expect(await screen.findByRole("alert")).toHaveProperty(
      "textContent",
      expect.stringContaining("do not match"),
    );
    expect(signUp).not.toHaveBeenCalled();
  });

  it("refuses a password shorter than Firebase allows", async () => {
    renderPage();
    fill("new@desk.test", "abc", "abc");
    expect((await screen.findByRole("alert")).textContent).toContain("at least 6");
    expect(signUp).not.toHaveBeenCalled();
  });

  it("creates the account and opens the inbox", async () => {
    renderPage();
    fill("new@desk.test", "secret123", "secret123");
    await waitFor(() => expect(screen.getByText("inbox")).toBeTruthy());
    expect(signUp).toHaveBeenCalledWith("new@desk.test", "secret123");
  });

  it("links back to sign-in", () => {
    renderPage();
    expect(screen.getByRole("link", { name: "Sign in" }).getAttribute("href")).toBe("/signin");
  });
});
