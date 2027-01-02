import { fold } from "./text";

/** Where a key leads in a list of options, or null when it leads nowhere. */
export function nextOption(labels: string[], current: number, key: string): number | null {
  const last = labels.length - 1;
  if (key === "ArrowDown") return Math.min(current + 1, last);
  if (key === "ArrowUp") return Math.max(current - 1, 0);
  if (key === "Home") return 0;
  if (key === "End") return last;
  if (key.length !== 1) return null;
  const letter = fold(key);
  for (let step = 1; step <= labels.length; step++) {
    const index = (current + step) % labels.length;
    if (fold(labels[index]!).startsWith(letter)) return index;
  }
  return null;
}
