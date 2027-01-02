import { expect, test } from "vitest";
import type { Money, VoucherMonth } from "../api";
import {
  emptyForm,
  guessCategory,
  previewAfter,
  validateEntry,
  type EntryForm,
} from "./entry-form";

const money = { month: "2026-10", balance: "1460.00", forecast: false } as Money;
const vale = { balance: "412.00" } as VoucherMonth;
const TODAY = "2026-10-18";
const form = (changes: Partial<EntryForm> = {}): EntryForm => ({
  ...emptyForm(TODAY),
  amount: "62.00",
  description: "Pizza de domingo",
  category: "Lazer",
  method: "Itaú",
  ...changes,
});

test("a complete form has no errors", () => expect(validateEntry(form(), vale)).toEqual({}));

test.each<[Partial<EntryForm>, Record<string, string>]>([
  [{ amount: "0.00" }, { amount: "Escreva quanto foi." }],
  [{ description: "  " }, { description: "Escreva o que foi, para achar depois." }],
  [{ date: "" }, { date: "Escreva quando foi." }],
  [{ method: "" }, { method: "Escolha como pagou." }],
  [{ kind: "income", method: "" }, {}],
  [
    { method: "Alelo" },
    { category: "O Alelo só vale para alimentação. Troque a categoria ou o cartão." },
  ],
  [
    { method: "Alelo", category: "Mercado", amount: "412.01" },
    { amount: "O Alelo tem R$\u00a0412. Use outro cartão ou um valor menor." },
  ],
  [{ method: "Alelo", category: "Mercado", amount: "412.00" }, {}],
  [{ kind: "installment", total: "" }, { total: "Escreva de 1 a 120 vezes." }],
  [{ kind: "installment", total: "121" }, { total: "Escreva de 1 a 120 vezes." }],
  [
    { kind: "installment", total: "3", paidBefore: "3" },
    { paidBefore: "As já pagas precisam ser menos que o total." },
  ],
  [{ kind: "installment", total: "3", paidBefore: "2" }, {}],
  [{ person: null, newPerson: " " }, { newPerson: "Escreva o nome da pessoa." }],
])("%o has the errors %o", (changes, errors) =>
  expect(validateEntry(form(changes), vale)).toEqual(errors),
);

test("without the food voucher on record, nothing says its balance", () =>
  expect(validateEntry(form({ method: "Alelo", category: "Mercado" }), null)).toEqual({}));

const AFTER = "Depois dele, vamos ter";
test.each<[Partial<EntryForm>, string, string]>([
  [{}, AFTER, "1398.00"],
  [{ person: "Marina" }, AFTER, "1460.00"],
  [{ person: null, newPerson: "Lucas" }, AFTER, "1460.00"],
  [{ kind: "income" }, "Com ele, vamos ter", "1522.00"],
  [{ method: "Alelo" }, "Depois dele, o Alelo fica com", "350.00"],
])("the preview of %o is %s %s", (changes, label, amount) =>
  expect(previewAfter(form(changes), money, vale, TODAY)).toEqual({ label, amount }),
);

test.each<Partial<EntryForm>>([
  { date: "2026-09-30" },
  { date: "" },
  { kind: "installment", total: "5", paidBefore: "1" },
  { kind: "income", date: "2026-10-19" },
])("%o does not change the money of today, so there is no preview", (changes) =>
  expect(previewAfter(form(changes), money, vale, TODAY)).toBeNull(),
);

test("the third of five installments may count in this month", () =>
  expect(
    previewAfter(
      form({ kind: "installment", total: "5", paidBefore: "2", date: "2026-08-20" }),
      money,
      vale,
      TODAY,
    )?.amount,
  ).toBe("1398.00"));

test.each([
  ["pizza com amigos", "Lazer"],
  ["gasolina", "Transporte"],
  ["racao", "Pets"],
  ["Ração", "Pets"],
  ["farm", "Saúde"],
  ["xyz", null],
  ["", null],
])("%s is %s", (text, category) => expect(guessCategory(text)).toBe(category));
