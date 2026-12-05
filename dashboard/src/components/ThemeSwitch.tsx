import { type ReactNode, useState } from "react";
import { getThemePref, setThemePref, type ThemePref } from "../lib/theme";
import { Monitor, Moon, Sun } from "./Icons";

const OPTIONS: { pref: ThemePref; label: string; icon: ReactNode }[] = [
  { pref: "system", label: "Use system theme", icon: <Monitor size={16} /> },
  { pref: "light", label: "Light theme", icon: <Sun size={16} /> },
  { pref: "dark", label: "Dark theme", icon: <Moon size={16} /> },
];

/** Light / dark / system switch for the sidebar. */
export function ThemeSwitch() {
  const [pref, setPref] = useState<ThemePref>(getThemePref);

  return (
    <div className="theme-switch" role="radiogroup" aria-label="Theme">
      {OPTIONS.map((o) => (
        <button
          key={o.pref}
          type="button"
          role="radio"
          aria-checked={pref === o.pref}
          aria-label={o.label}
          title={o.label}
          onClick={() => {
            setThemePref(o.pref);
            setPref(o.pref);
          }}
        >
          {o.icon}
        </button>
      ))}
    </div>
  );
}
