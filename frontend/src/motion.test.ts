import { afterEach, expect, test, vi } from "vitest";
import { countUp } from "./motion/animate";

afterEach(() => vi.unstubAllGlobals());

test("with reduced motion, the number is ready in the first call", () => {
  vi.stubGlobal("document", { documentElement: { classList: { contains: () => false } } });
  vi.stubGlobal("matchMedia", () => ({ matches: true }));
  const show = vi.fn();
  const onEnd = vi.fn();
  countUp(0, 1460, 900, show, { delay: 300, onEnd });
  expect(show.mock.calls).toEqual([[1460]]);
  expect(onEnd).toHaveBeenCalledOnce();
});
