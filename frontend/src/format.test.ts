import { expect, test } from "vitest";
import {
  addMonths,
  calendarOf,
  dayAndMonth,
  formatReais,
  monthAndYear,
  monthsBetween,
  parseMoney,
  sumMoney,
} from "./format";

test.each([
  ["1.234,56", "1234.56"],
  ["1234,5", "1234.5"],
  ["R$ 64,37", "64.37"],
  ["1.500", "1500"],
  ["318.46", "318.46"],
  ["10", "10"],
])("reads %s as %s", (text, expected) => {
  expect(parseMoney(text)).toBe(expected);
});

test.each(["", "abc", "-5", "1,234", "1.23.4", "1,2,3"])("rejects %s", (text) => {
  expect(parseMoney(text)).toBeNull();
});

test("month arithmetic crosses years", () => {
  expect(addMonths("2026-12", 1)).toBe("2027-01");
  expect(addMonths("2027-01", -1)).toBe("2026-12");
  expect(monthsBetween("2026-11", "2027-02")).toBe(3);
  expect(monthAndYear("2027-03")).toBe("março de 2027");
});

test("totals are exact in cents", () => {
  expect(sumMoney(["0.10", "0.20", "-1.00"])).toBe("-0.70");
  expect(sumMoney([])).toBe("0.00");
});

test("the calendar starts on Monday", () => {
  expect(calendarOf("2026-12").blanks).toBe(2);
  expect(calendarOf("2027-08").blanks).toBe(0);
  expect(calendarOf("2028-02").days.at(-1)).toBe("2028-02-29");
  expect(dayAndMonth("2026-12-05")).toBe("5 de dez");
});

test.each([
  ["1460.00", "R$\u00a01.460"],
  ["-200.50", "− R$\u00a0201"],
  ["0.00", "R$\u00a00"],
])("%s is shown in whole reais as %s", (value, text) => expect(formatReais(value)).toBe(text));
