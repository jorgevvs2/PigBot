import { useSyncExternalStore } from "react";

const KEY = "pigbot-theme";
type Theme = "claro" | "escuro";
/** The color of the page (--pag), which the browser uses around the site. */
const BAR: Record<Theme, string> = { claro: "#e9f6f7", escuro: "#0b2a2c" };

/** Null while nobody chose: the theme is then the one of the device. */
let chosen: Theme | null = null;
const listeners = new Set<() => void>();

function saved(): Theme | null {
  try {
    const theme = localStorage.getItem(KEY);
    return theme === "claro" || theme === "escuro" ? theme : null;
  } catch {
    return null;
  }
}

function isDark(): boolean {
  return document.documentElement.dataset.tema === "escuro";
}

function apply(theme: Theme) {
  document.documentElement.dataset.tema = theme;
  document.querySelector<HTMLMetaElement>('meta[name="theme-color"]')!.content = BAR[theme];
  listeners.forEach((listener) => listener());
}

/** index.html already painted the same theme. This one also follows the device from now on. */
export function startTheme() {
  const device = matchMedia("(prefers-color-scheme: dark)");
  const follow = () => apply(chosen ?? (device.matches ? "escuro" : "claro"));
  chosen = saved();
  follow();
  device.addEventListener("change", follow);
}

/** The origin is the button: the new color will open in a circle from it. */
export function toggleTheme(_origin: DOMRect) {
  chosen = isDark() ? "claro" : "escuro";
  try {
    localStorage.setItem(KEY, chosen);
  } catch {
    // The choice just does not survive a reload.
  }
  apply(chosen);
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => void listeners.delete(listener);
}

export function useTheme(): { dark: boolean; toggle(origin: DOMRect): void } {
  return { dark: useSyncExternalStore(subscribe, isDark), toggle: toggleTheme };
}
