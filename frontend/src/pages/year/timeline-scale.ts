const MOST_LINES = 6;

/** Where the axis of amounts ends, and the distance between its lines. Only for drawing. */
export function timelineScale(
  values: number[],
  onlyInstallments: boolean,
): { top: number; step: number } {
  let step = onlyInstallments ? 250 : 1000;
  // A little room above the peak, for its label.
  const peak = Math.max(0, ...values) * 1.08;
  while (peak / step > MOST_LINES) step *= 2;
  return { top: Math.max(1, Math.ceil(peak / step)) * step, step };
}
