import { expect, test } from "vitest";
import type { Card, Movement } from "../../api";
import { dateOf, dayName, detailOf, reasonOf, stateOf } from "./texts";

const TODAY = "2026-10-18";
const CARDS = [{ payment_method: "Itaú", name: "Itaú Azul" }] as Card[];
const movement = (changes: Partial<Movement>): Movement => ({
  entry_id: "x",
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

test("the day has a name", () => {
  expect(dayName("2026-10-18", TODAY)).toEqual(["Hoje", "domingo"]);
  expect(dayName("2026-10-17", TODAY)).toEqual(["Ontem", "sábado"]);
  expect(dayName("2026-10-19", TODAY)).toEqual(["Amanhã", "segunda"]);
  expect(dayName("2026-10-15", TODAY)).toEqual(["Quinta", ""]);
});

test("a purchase on a card says in which invoice it is", () => {
  const m = movement({});
  expect(detailOf(m, CARDS)).toBe("Saúde, no Itaú Azul");
  expect(stateOf(m, TODAY)).toBe("Na fatura");
  expect(reasonOf(m, CARDS, TODAY)).toBe(
    "Comprada no dia 18 no cartão Itaú Azul. Está na fatura que vence em 30 de out.",
  );
});

test("a card purchase of an unknown day is on the day its invoice is due", () => {
  const m = movement({ charged_on: null, occurred_on: null });
  expect(dateOf(m, "2026-10")).toBe("2026-10-30");
  expect(reasonOf(m, CARDS, TODAY)).toBe(
    "Data da compra não informada. Está na fatura do cartão Itaú Azul que vence em 30 de out.",
  );
});

test("the due date of another month stays inside the month on screen", () => {
  expect(dateOf(movement({ charged_on: null, due_date: "2026-11-30" }), "2026-10")).toBe(
    "2026-10-30",
  );
});

test("a bill says when it is due", () => {
  const bill = { kind: "fixed", payment_method: "Boleto" } as const;
  const late = movement({ ...bill, charged_on: "2026-10-10" });
  expect(stateOf(late, TODAY)).toBe("Falta pagar");
  const next = movement({ ...bill, charged_on: "2026-10-25" });
  expect(stateOf(next, TODAY)).toBe("Vence dia 25");
  expect(reasonOf(next, CARDS, TODAY)).toBe(
    "Vence no dia 25, no boleto. O valor já conta no que saiu.",
  );
  expect(stateOf(movement({ ...bill, settled: true }), TODAY)).toBe("Pago");
});

test("what is of somebody else says who pays", () => {
  const m = movement({ person: "Marina" });
  expect(detailOf(m, CARDS)).toBe("Para outra pessoa, não sai do nosso dinheiro");
  expect(stateOf(m, TODAY)).toBe("Marina vai pagar");
  expect(stateOf({ ...m, reimbursed: true }, TODAY)).toBe("Marina já pagou");
});

test("an income that did not come yet is not counted", () => {
  const m = movement({ kind: "fixed_income", payment_method: null, charged_on: "2026-10-20" });
  expect(stateOf(m, TODAY)).toBe("Ainda vai cair");
  expect(reasonOf(m, CARDS, TODAY)).toBe("Ainda não caiu. Entra na conta no dia 20.");
  expect(reasonOf({ ...m, settled: true }, CARDS, TODAY)).toBe(
    "Entrou no dinheiro que temos no dia 20.",
  );
});

test("an installment says which one it is", () => {
  const m = movement({ kind: "installment", installment: 2, total_months: 3 });
  expect(reasonOf(m, CARDS, TODAY)).toMatch(/^Parcela 2 de 3\. Está na fatura/);
});
