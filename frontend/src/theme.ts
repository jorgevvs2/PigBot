import { useSyncExternalStore } from "react";
import { motionAllowed } from "./motion";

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

/** The new color opens in a circle from the button. */
export function toggleTheme(button: DOMRect) {
  const theme: Theme = isDark() ? "claro" : "escuro";
  chosen = theme;
  try {
    localStorage.setItem(KEY, chosen);
  } catch {
    // The choice just does not survive a reload.
  }
  if (!("startViewTransition" in document) || !motionAllowed()) return apply(theme);
  const x = button.left + button.width / 2;
  const y = button.top + button.height / 2;
  const radius = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
  document
    .startViewTransition(() => apply(theme))
    .ready.then(() =>
      document.documentElement.animate(
        { clipPath: [`circle(0 at ${x}px ${y}px)`, `circle(${radius}px at ${x}px ${y}px)`] },
        {
          duration: 750,
          easing: "cubic-bezier(0.5, 0, 0.2, 1)",
          pseudoElement: "::view-transition-new(root)",
        },
      ),
    )
    // A second click interrupts it, and the theme is changed all the same.
    .catch(() => {});
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => void listeners.delete(listener);
}

export function useTheme(): { dark: boolean; toggle(origin: DOMRect): void } {
  return { dark: useSyncExternalStore(subscribe, isDark), toggle: toggleTheme };
}
