import { animate, easeInOut } from "./animate";
import { motionAllowed } from "../motion";

/** How fast the page reaches the place that the wheel asked for. */
const PACE = 6.5;
/** A wheel moves in whole notches. A trackpad sends many small steps and has its own inertia. */
const NOTCH = 120;
const GESTURE = 250;

let stopTop: (() => void) | null = null;
let glide: { y: number; target: number; frame: number } | null = null;

function jump(y: number) {
  scrollTo({ top: y, behavior: "instant" });
}

function stopGlide() {
  if (glide) cancelAnimationFrame(glide.frame);
  glide = null;
}

function stopScrollingUp() {
  stopTop?.();
  stopTop = null;
}

export function stopScrolling() {
  stopGlide();
  stopScrollingUp();
}

/** Speeds up and brakes. Any touch on the wheel, the screen or the keyboard stops it. */
export function scrollToTop() {
  stopScrolling();
  const from = scrollY;
  if (from < 2) return;
  const ms = Math.min(1150, Math.max(500, 450 + from * 0.22));
  stopTop = animate(ms, (x) => jump(from * (1 - x)), {
    ease: easeInOut,
    onEnd: () => (stopTop = null),
  });
}

export interface Wheel {
  deltaX: number;
  deltaY: number;
  deltaMode: number;
  /** Not in the standard, but every browser sends it. */
  wheelDeltaY?: number;
  ctrlKey: boolean;
  shiftKey: boolean;
  altKey: boolean;
  metaKey: boolean;
}

export function isMouseWheel(event: Wheel): boolean {
  if (event.ctrlKey || event.shiftKey || event.altKey || event.metaKey) return false;
  if (event.deltaX !== 0 || event.deltaY === 0) return false;
  if (event.deltaMode !== 0) return true;
  const notches = event.wheelDeltaY ?? 0;
  return notches !== 0 && notches % NOTCH === 0;
}

/** A list, a panel or a field that scrolls by itself stays with the browser. */
function scrollsInside(target: EventTarget | null): boolean {
  let element = target instanceof Element ? target : null;
  for (; element && element !== document.body; element = element.parentElement) {
    if (element.scrollHeight <= element.clientHeight + 1) continue;
    if (/auto|scroll/.test(getComputedStyle(element).overflowY)) return true;
  }
  return false;
}

function run(now: number, before: number) {
  if (!glide) return;
  // Something else moved the page: it has the last word.
  if (Math.abs(scrollY - glide.y) > 3) return stopGlide();
  const seconds = Math.min(0.05, (now - before) / 1000);
  glide.y += (glide.target - glide.y) * (1 - Math.exp(-seconds * PACE));
  const arrived = Math.abs(glide.target - glide.y) < 0.5;
  if (arrived) glide.y = glide.target;
  jump(glide.y);
  if (arrived) return stopGlide();
  glide.frame = requestAnimationFrame((next) => run(next, now));
}

export function startSmoothScroll() {
  let trackpadUntil = 0;
  function onWheel(event: WheelEvent) {
    stopScrollingUp();
    if (!isMouseWheel(event)) {
      trackpadUntil = event.timeStamp + GESTURE;
      return stopGlide();
    }
    if (event.timeStamp < trackpadUntil || event.defaultPrevented || !motionAllowed()) return;
    if (document.querySelector("dialog[open]") || scrollsInside(event.target)) return;
    event.preventDefault();
    const unit = event.deltaMode === 1 ? 33 : event.deltaMode === 2 ? innerHeight : 1;
    const end = document.documentElement.scrollHeight - innerHeight;
    const target = (glide?.target ?? scrollY) + event.deltaY * unit;
    const inside = Math.min(end, Math.max(0, target));
    if (glide) {
      glide.target = inside;
      return;
    }
    const start = performance.now();
    glide = { y: scrollY, target: inside, frame: 0 };
    glide.frame = requestAnimationFrame((now) => run(now, start));
  }
  addEventListener("wheel", onWheel, { passive: false });
  addEventListener("touchstart", stopScrolling, { passive: true });
  addEventListener("keydown", stopScrolling);
  return () => {
    stopScrolling();
    removeEventListener("wheel", onWheel);
    removeEventListener("touchstart", stopScrolling);
    removeEventListener("keydown", stopScrolling);
  };
}
