import { expect, test } from "vitest";
import { isMouseWheel, type Wheel } from "./smooth-scroll";

const notch: Wheel = {
  deltaX: 0,
  deltaY: 100,
  deltaMode: 0,
  wheelDeltaY: -120,
  ctrlKey: false,
  shiftKey: false,
  altKey: false,
  metaKey: false,
};

test("only the wheel of a mouse gets the smooth scroll", () => {
  expect(isMouseWheel(notch)).toBe(true);
  expect(isMouseWheel({ ...notch, deltaY: 3, deltaMode: 1, wheelDeltaY: undefined })).toBe(true);
  expect(isMouseWheel({ ...notch, deltaY: 12, wheelDeltaY: -36 })).toBe(false);
  expect(isMouseWheel({ ...notch, deltaX: 4 })).toBe(false);
});

test("zoom and sideways scrolling stay with the browser", () => {
  expect(isMouseWheel({ ...notch, ctrlKey: true })).toBe(false);
  expect(isMouseWheel({ ...notch, shiftKey: true })).toBe(false);
  expect(isMouseWheel({ ...notch, metaKey: true })).toBe(false);
});
