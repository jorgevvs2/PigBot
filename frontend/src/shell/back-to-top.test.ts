import { expect, test } from "vitest";
import { showsBackToTop } from "./back-to-top";

const desktop = { end: 2000, height: 800, phone: false, goingUp: false };
const phone = { ...desktop, phone: true };

test("on the computer, appears after some scrolling", () => {
  expect(showsBackToTop({ ...desktop, y: 400 })).toBe(false);
  expect(showsBackToTop({ ...desktop, y: 500 })).toBe(true);
  // Short pages: half of the way, but never less than 120 px.
  expect(showsBackToTop({ ...desktop, end: 271, y: 140 })).toBe(true);
  expect(showsBackToTop({ ...desktop, end: 100, y: 100 })).toBe(false);
});

test("on the phone, only when going up or at the end, so that it covers no amount", () => {
  expect(showsBackToTop({ ...phone, y: 900 })).toBe(false);
  expect(showsBackToTop({ ...phone, y: 900, goingUp: true })).toBe(true);
  expect(showsBackToTop({ ...phone, y: 1950 })).toBe(true);
  expect(showsBackToTop({ ...phone, y: 300, goingUp: true })).toBe(false);
});
