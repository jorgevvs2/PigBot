import { useEffect, useRef, useState, type RefObject } from "react";

const MOTION_KEY = "pigbot-motion";
const INTRO_KEY = "pigbot-intro";
/** Sent to the window when the animations are paused or come back. */
export const MOTION_CHANGED = "pigbot-motion-changed";
const ARRIVING = ".panel, .balance, .stat, .bank, .quick, .goal";

/** Storage can be blocked by the browser, and animations must not break the site. */
function read(storage: () => Storage, key: string): string | null {
  try {
    return storage().getItem(key);
  } catch {
    return null;
  }
}

function write(storage: () => Storage, key: string, value: string) {
  try {
    storage().setItem(key, value);
  } catch {
    // The choice just does not survive a reload.
  }
}

const local = () => localStorage;
const session = () => sessionStorage;

export function motionAllowed(): boolean {
  return (
    !document.documentElement.classList.contains("no-motion") &&
    !matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

/** Call before the first render, so nothing moves when animations are paused. */
export function restoreMotion() {
  document.documentElement.classList.toggle("no-motion", read(local, MOTION_KEY) === "off");
}

export function useMotionToggle() {
  const [on, setOn] = useState(() => !document.documentElement.classList.contains("no-motion"));
  function toggle() {
    document.documentElement.classList.toggle("no-motion", on);
    write(local, MOTION_KEY, on ? "off" : "on");
    setOn(!on);
    dispatchEvent(new Event(MOTION_CHANGED));
  }
  return { on, toggle };
}

/** The opening plays once per browser tab. */
export function introPending(): boolean {
  return motionAllowed() && read(session, INTRO_KEY) === null;
}

export function markIntroSeen() {
  write(session, INTRO_KEY, "1");
}

/** On narrow screens, brings the chosen item of a sideways list into view. */
export function useCentered<T extends HTMLElement>(selector: string, chosen: string) {
  const list = useRef<T>(null);
  useEffect(() => {
    const item = list.current?.querySelector<HTMLElement>(selector);
    if (!list.current || !item) return;
    const [outer, inner] = [list.current.getBoundingClientRect(), item.getBoundingClientRect()];
    list.current.scrollLeft += inner.left - outer.left - (outer.width - inner.width) / 2;
  }, [selector, chosen]);
  return list;
}

/** Marks each card the first time it enters the screen; the CSS animates it. */
export function useArrivals(container: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const root = container.current;
    if (!root) return;
    const seen = new WeakSet<Element>();
    const visible = new IntersectionObserver(
      (entries) => {
        for (const { isIntersecting, target } of entries) {
          if (!isIntersecting) continue;
          seen.add(target);
          target.setAttribute("data-arrived", "");
          visible.unobserve(target);
        }
      },
      { threshold: 0.09 },
    );
    const observe = () => {
      for (const card of root.querySelectorAll(ARRIVING)) if (!seen.has(card)) visible.observe(card);
    };
    observe();
    const added = new MutationObserver(observe);
    added.observe(root, { childList: true, subtree: true });
    return () => {
      visible.disconnect();
      added.disconnect();
    };
  }, [container]);
}
