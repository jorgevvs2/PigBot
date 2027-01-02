import { expect, test } from "vitest";
import type { Movement } from "../../api";
import {
  cleared,
  dayTotals,
  dotSize,
  itemsOf,
  matches,
  NO_FILTERS,
  readFilters,
  writeFilters,
  type Filters,
} from "./filters";

const movement = (changes: Partial<Movement>): Movement => ({
  entry_id: changes.description ?? "x",
  kind: "single",
  description: "Farmácia",
  category: "Saúde",
  payment_method: "Itaú",
  amount: "48.00",
  due_date: "2026-10-30",
  occurred_on: "2026-10-18",
  installment: null,
  total_months: null,
  person: null,
  settled: false,
  reimbursed: false,
  created_at: "2026-10-18T10:00:00-03:00",
  settle_month: "2026-10",
  charged_on: "2026-10-18",
  ...changes,
});
const filters = (changes: Partial<Filters>): Filters => ({ ...NO_FILTERS, ...changes });

const pharmacy = movement({});
const market = movement({ description: "Feira", category: "Mercado", payment_method: "Pix", settled: true });
const gift = movement({ description: "Presente", person: "Marina", amount: "120.00" });
const extra = movement({ description: "Extra", kind: "income", payment_method: null, settled: true });
const voucher = movement({ description: "Padaria", payment_method: "Alelo", settled: true });
const saved = movement({ description: "Aporte", kind: "contribution", payment_method: "Nubank" });
const all = [pharmacy, market, gift, extra, voucher, saved];
const names = (items: Movement[]) => items.map((m) => m.description);

test("without filters everything passes", () => {
  expect(all.every((m) => matches(m, NO_FILTERS))).toBe(true);
});

test("any option of a group is enough, and every group must pass", () => {
  const two = filters({ methods: ["Itaú", "Pix"] });
  expect(matches(pharmacy, two)).toBe(true);
  expect(matches(market, two)).toBe(true);
  const both = filters({ methods: ["Itaú", "Pix"], categories: ["Mercado"] });
  expect(matches(pharmacy, both)).toBe(false);
  expect(matches(market, both)).toBe(true);
});

test("the states tell apart what is paid, in an invoice and to be given back", () => {
  const only = (state: Filters["states"][number]) =>
    names(all.filter((m) => matches(m, filters({ states: [state] }))));
  expect(only("fatura")).toEqual(["Farmácia"]);
  expect(only("receber")).toEqual(["Presente"]);
  expect(only("pago")).toEqual(["Feira", "Padaria"]);
  expect(matches({ ...gift, reimbursed: true }, filters({ states: ["receber"] }))).toBe(false);
});

test("an extra income is not a fixed one", () => {
  const extras = filters({ kinds: ["income"] });
  expect(matches(extra, extras)).toBe(true);
  expect(matches({ ...extra, kind: "fixed_income" }, extras)).toBe(false);
});

test("the search ignores accents and capital letters", () => {
  expect(names(itemsOf(all, "tudo", NO_FILTERS, " FARMACIA "))).toEqual(["Farmácia"]);
  expect(names(itemsOf(all, "tudo", NO_FILTERS, "mercado"))).toEqual(["Feira"]);
});

test("each tab has its own movements", () => {
  expect(names(itemsOf(all, "tudo", NO_FILTERS, ""))).toEqual([
    "Farmácia",
    "Feira",
    "Presente",
    "Extra",
  ]);
  expect(names(itemsOf(all, "receitas", NO_FILTERS, ""))).toEqual(["Extra"]);
  expect(names(itemsOf(all, "alelo", NO_FILTERS, ""))).toEqual(["Padaria"]);
});

test("the food voucher is found when somebody asks for it", () => {
  expect(names(itemsOf(all, "tudo", filters({ methods: ["Alelo"] }), ""))).toEqual(["Padaria"]);
  expect(names(itemsOf(all, "tudo", NO_FILTERS, "padaria"))).toEqual(["Padaria"]);
});

test("what belongs to somebody else, was saved or is from the voucher does not leave our money", () => {
  const done = { ...saved, settled: true };
  expect(dayTotals([pharmacy, gift, voucher, done, extra])).toEqual({ out: "48.00", in: "48.00" });
  expect(dayTotals([voucher], true)).toEqual({ out: "48.00", in: "0.00" });
});

test("the dot grows with the amount, between two limits", () => {
  expect(dotSize("0.10")).toBe(16);
  expect(dotSize("20.00")).toBe(16);
  expect(dotSize("100.00")).toBe(24);
  expect(dotSize("320.00")).toBe(46);
  expect(dotSize("9000.00")).toBe(46);
});

test("the filters survive in the address", () => {
  const chosen = filters({ kinds: ["fixed"], methods: ["Itaú", "Banco, do Zé"], states: ["fatura"] });
  const params = writeFilters(new URLSearchParams("aba=alelo"), chosen);
  expect(readFilters(new URLSearchParams(params.toString()))).toEqual(chosen);
  expect(params.get("aba")).toBe("alelo");
  expect(cleared(params).toString()).toBe("aba=alelo");
  expect(readFilters(new URLSearchParams("tipo=nada&situacao=Pendente"))).toEqual(NO_FILTERS);
});
