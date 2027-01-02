import { expect, test } from "vitest";
import { nextOption } from "./select-keys";

const labels = ["Itaú", "Mercado Pago", "Nubank", "Água", "Mercado"];

test.each([
  ["ArrowDown", 0, 1],
  ["ArrowDown", 4, 4],
  ["ArrowUp", 2, 1],
  ["ArrowUp", 0, 0],
  ["Home", 3, 0],
  ["End", 1, 4],
])("%s from %i goes to %i", (key, from, to) => expect(nextOption(labels, from, key)).toBe(to));

test("a letter goes to the next option that starts with it, whatever the accent", () => {
  expect(nextOption(labels, 0, "m")).toBe(1);
  expect(nextOption(labels, 1, "M")).toBe(4);
  expect(nextOption(labels, 4, "m")).toBe(1);
  expect(nextOption(labels, 0, "a")).toBe(3);
});

test("other keys choose nothing", () => {
  expect(nextOption(labels, 0, "z")).toBeNull();
  expect(nextOption(labels, 0, "Shift")).toBeNull();
});
