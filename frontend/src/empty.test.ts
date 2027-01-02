import { expect, test } from "vitest";
import type { Card, Entry, MonthData } from "./api";
import { isBrandNew } from "./empty";

const nothing = { vale: null } as MonthData;
const entry = { id: "1" } as Entry;
const card = { payment_method: "Itaú" } as Card;

test("only an account without entries and cards is brand new", () => {
  expect(isBrandNew(nothing, [], [])).toBe(true);
  expect(isBrandNew(nothing, [entry], [])).toBe(false);
  expect(isBrandNew(nothing, [], [card])).toBe(false);
  expect(isBrandNew({ vale: {} } as MonthData, [], [])).toBe(false);
});

test("an empty month with history is not brand new", () => {
  expect(isBrandNew(nothing, [entry], [card])).toBe(false);
});
