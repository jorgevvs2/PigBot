import { expect, test } from "vitest";
import { goalMood } from "./moods";

test.each([
  [0, "scared"],
  [15, "scared"],
  [16, "sad"],
  [35, "sad"],
  [36, "neutral"],
  [55, "neutral"],
  [56, "calm"],
  [80, "calm"],
  [81, "happy"],
  [99, "happy"],
  [100, "full"],
])("a goal at %i%% leaves Pigbot %s", (percent, mood) => expect(goalMood(percent)).toBe(mood));
