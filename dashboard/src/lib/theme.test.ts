import { afterEach, describe, expect, it, vi } from "vitest";
import { applyTheme, getThemePref, resolveTheme, setThemePref } from "./theme";

function fakeSystem(dark: boolean) {
  vi.stubGlobal(
    "matchMedia",
    vi.fn(() => ({ matches: dark, addEventListener: vi.fn(), removeEventListener: vi.fn() })),
  );
}

afterEach(() => {
  localStorage.clear();
  delete document.documentElement.dataset.theme;
  vi.unstubAllGlobals();
});

describe("theme", () => {
  it("follows the system when nothing is chosen", () => {
    expect(getThemePref()).toBe("system");
    expect(resolveTheme("system", true)).toBe("dark");
    expect(resolveTheme("system", false)).toBe("light");
  });

  it("an explicit choice wins over the system", () => {
    expect(resolveTheme("light", true)).toBe("light");
    expect(resolveTheme("dark", false)).toBe("dark");
  });

  it("saves the choice and sets data-theme on <html>", () => {
    fakeSystem(true);
    setThemePref("light");
    expect(getThemePref()).toBe("light");
    expect(document.documentElement.dataset.theme).toBe("light");
  });

  it("going back to system forgets the choice", () => {
    fakeSystem(true);
    setThemePref("light");
    setThemePref("system");
    expect(localStorage.getItem("desk-theme")).toBeNull();
    expect(document.documentElement.dataset.theme).toBe("dark");
  });

  it("ignores an unknown saved value", () => {
    fakeSystem(false);
    localStorage.setItem("desk-theme", "purple");
    expect(getThemePref()).toBe("system");
    expect(applyTheme()).toBe("light");
  });
});
