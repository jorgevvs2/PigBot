import { expect, test } from "vitest";
import { bringToFront } from "./stack";

test("the chosen card goes to the front, which is the end", () =>
  expect(bringToFront(["a", "b", "c"], "a")).toEqual(["b", "c", "a"]));

test("an unknown card changes nothing", () =>
  expect(bringToFront(["a", "b", "c"], "x")).toEqual(["a", "b", "c"]));
