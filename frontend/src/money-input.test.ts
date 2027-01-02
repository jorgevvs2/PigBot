import { expect, test } from "vitest";
import { addMoney, roundMoney, typeMoney } from "./money-input";

test.each([
  ["6200", "62.00"],
  ["R$ 62,005", "620.05"],
  ["5", "0.05"],
  ["", "0.00"],
  ["9999999999999", "9999999999.99"],
])("typing %s gives %s", (typed, amount) => expect(typeMoney(typed)).toBe(amount));

test.each([
  ["0.10", "0.20", "0.30"],
  ["1460.00", "-62.00", "1398.00"],
  ["10.00", "-10.05", "-0.05"],
  ["9999999999.99", "0.01", "10000000000.00"],
])("%s and %s add up to %s", (a, b, total) => expect(addMoney(a, b)).toBe(total));

test.each([
  ["1460.49", "1460"],
  ["1460.50", "1461"],
  ["-0.40", "0"],
  ["-10.50", "-11"],
])("%s is shown as %s", (value, shown) => expect(roundMoney(value)).toBe(shown));
