import { expect, test } from "vitest";
import { timelineScale } from "./timeline-scale";

test("leaves room above the peak", () => {
  expect(timelineScale([3150, 3890, 1790], false)).toEqual({ top: 5000, step: 1000 });
  expect(timelineScale([640, 720, 480], true)).toEqual({ top: 1000, step: 250 });
});

test("a year without expenses still has a scale", () => {
  expect(timelineScale([0, 0], false)).toEqual({ top: 1000, step: 1000 });
  expect(timelineScale([], true)).toEqual({ top: 250, step: 250 });
});

test("large amounts do not fill the chart with lines", () => {
  const { top, step } = timelineScale([48_000], false);
  expect(top).toBeGreaterThan(48_000);
  expect(top % step).toBe(0);
  expect(top / step).toBeLessThanOrEqual(6);
});
