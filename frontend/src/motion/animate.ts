import { motionAllowed } from "../motion";

type Ease = (x: number) => number;

export const easeOut: Ease = (x) => 1 - (1 - x) ** 4;
export const easeInOut: Ease = (x) => (x < 0.5 ? 4 * x ** 3 : 1 - (-2 * x + 2) ** 3 / 2);
export const linear: Ease = (x) => x;

interface Options {
  ease?: Ease;
  delay?: number;
  onEnd?: () => void;
}

/**
 * Calls step with 0 to 1 during the time in ms. Without motion, calls it once, with 1, right away.
 * Returns how to stop it.
 */
export function animate(ms: number, step: (x: number) => void, options: Options = {}): () => void {
  const { ease = easeOut, delay = 0, onEnd } = options;
  if (!motionAllowed()) {
    step(1);
    onEnd?.();
    return () => {};
  }
  let start: number | null = null;
  let frame = requestAnimationFrame(run);
  function run(now: number) {
    start ??= now + delay;
    const x = Math.min(1, (now - start) / ms);
    if (x >= 0) step(ease(x));
    if (x < 1) frame = requestAnimationFrame(run);
    else onEnd?.();
  }
  return () => cancelAnimationFrame(frame);
}

/** Runs the numbers from one to the other, only to display them. */
export function countUp(
  from: number,
  to: number,
  ms: number,
  show: (value: number) => void,
  options?: Options,
): () => void {
  return animate(ms, (x) => show(x === 1 ? to : from + (to - from) * x), options);
}
