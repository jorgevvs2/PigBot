import { expect, test } from "vitest";
import { validateCard, type CardForm } from "./card-form";

const form = (changes: Partial<CardForm>): CardForm => ({
  name: "Azul",
  bank: "Banco Exemplo",
  color: "blue",
  closing: "12",
  due: "20",
  ...changes,
});

test("a complete card has nothing wrong", () => {
  expect(validateCard(form({}))).toEqual({});
});

test("the name and the bank are needed", () => {
  expect(Object.keys(validateCard(form({ name: " ", bank: "" })))).toEqual(["name", "bank"]);
});

test("a card may have no days, but never only one of them", () => {
  expect(validateCard(form({ closing: "", due: "" }))).toEqual({});
  expect(validateCard(form({ closing: "" }))).toEqual({ closing: "Informe também o fechamento." });
  expect(validateCard(form({ due: "" }))).toEqual({ due: "Informe também o vencimento." });
});

test.each(["0", "32", "1.5", "-1", "x"])("%s is not a day", (day) => {
  expect(validateCard(form({ closing: day }))).toEqual({ closing: "Escreva um dia de 1 a 31." });
});
