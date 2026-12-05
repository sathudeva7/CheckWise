import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { ThemeSwitch } from "./ThemeSwitch";

afterEach(() => {
  cleanup();
  localStorage.clear();
  delete document.documentElement.dataset.theme;
});

describe("ThemeSwitch", () => {
  it("starts on the saved choice", () => {
    localStorage.setItem("desk-theme", "dark");
    render(<ThemeSwitch />);
    expect(screen.getByRole("radio", { name: "Dark theme" }).getAttribute("aria-checked")).toBe(
      "true",
    );
  });

  it("switches the page theme when a choice is clicked", () => {
    render(<ThemeSwitch />);
    expect(
      screen.getByRole("radio", { name: "Use system theme" }).getAttribute("aria-checked"),
    ).toBe("true");

    fireEvent.click(screen.getByRole("radio", { name: "Dark theme" }));
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(screen.getByRole("radio", { name: "Dark theme" }).getAttribute("aria-checked")).toBe(
      "true",
    );

    fireEvent.click(screen.getByRole("radio", { name: "Light theme" }));
    expect(document.documentElement.dataset.theme).toBe("light");
    expect(localStorage.getItem("desk-theme")).toBe("light");
  });
});
