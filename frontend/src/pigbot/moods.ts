export type Mood = "scared" | "sad" | "neutral" | "calm" | "happy";

/** How Pigbot feels about a goal: each mood goes up to its percentage. */
export function goalMood(percent: number): Mood | "full" {
  if (percent <= 15) return "scared";
  if (percent <= 35) return "sad";
  if (percent <= 55) return "neutral";
  if (percent <= 80) return "calm";
  return percent <= 99 ? "happy" : "full";
}
