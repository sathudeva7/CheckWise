// Light / dark theme for the Authority Desk. The officer's choice is kept in this browser only;
// "system" follows the computer's appearance setting. styles.css keys the dark colours on
// <html data-theme="dark">.

export type ThemePref = "system" | "light" | "dark";
export type Theme = "light" | "dark";

const KEY = "desk-theme";
const DARK_QUERY = "(prefers-color-scheme: dark)";

function isPref(v: unknown): v is ThemePref {
  return v === "system" || v === "light" || v === "dark";
}

function systemIsDark(): boolean {
  return typeof window.matchMedia === "function" && window.matchMedia(DARK_QUERY).matches;
}

export function getThemePref(): ThemePref {
  try {
    const v = window.localStorage.getItem(KEY);
    return isPref(v) ? v : "system";
  } catch {
    return "system"; // storage blocked (private mode, policy): follow the system
  }
}

export function resolveTheme(pref: ThemePref, systemDark: boolean): Theme {
  if (pref === "system") return systemDark ? "dark" : "light";
  return pref;
}

export function applyTheme(pref: ThemePref = getThemePref()): Theme {
  const theme = resolveTheme(pref, systemIsDark());
  document.documentElement.dataset.theme = theme;
  return theme;
}

export function setThemePref(pref: ThemePref): Theme {
  try {
    if (pref === "system") window.localStorage.removeItem(KEY);
    else window.localStorage.setItem(KEY, pref);
  } catch {
    // not saved, but still applied for this page
  }
  return applyTheme(pref);
}

/** Re-applies the theme when the computer's appearance changes and the choice is "system". */
export function watchSystemTheme(): () => void {
  if (typeof window.matchMedia !== "function") return () => undefined;
  const mq = window.matchMedia(DARK_QUERY);
  const onChange = () => {
    if (getThemePref() === "system") applyTheme("system");
  };
  mq.addEventListener("change", onChange);
  return () => mq.removeEventListener("change", onChange);
}
