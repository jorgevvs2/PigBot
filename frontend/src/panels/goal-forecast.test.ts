import { expect, test } from "vitest";
import { forecastText, refusalToSave } from "./goal-forecast";

const text = (...args: Parameters<typeof forecastText>) =>
  forecastText(...args).replaceAll("\u00a0", " ");

test("says when the goal is ready", () => {
  expect(text("1800.00", "200.00", "2026-10")).toBe(
    "Guardando R$ 200 por mês, fica pronta em julho de 2027, daqui a 9 meses.",
  );
  expect(text("200.00", "200.00", "2026-12")).toBe(
    "Guardando R$ 200 por mês, fica pronta em janeiro de 2027, daqui a 1 mês.",
  );
  expect(text("200.01", "200.00", "2026-10")).toContain("daqui a 2 meses");
});

test("has nothing to forecast without an amount, or with the goal complete", () => {
  expect(text("0.00", "200.00", "2026-10")).toBe("Meta completa. Conseguimos!");
  expect(text("1800.00", "0.00", "2026-10")).toBe("");
});

test("refuses what does not fit in the goal or in the money we have", () => {
  const refuse = (amount: string, remaining: string | null, available: string | null) =>
    refusalToSave(amount, remaining, available)?.replaceAll("\u00a0", " ");
  expect(refuse("0.00", "1800.00", "500.00")).toBe("Escreva um valor para guardar.");
  expect(refuse("10.00", "0.00", "500.00")).toBe("Esta meta já está completa. Escolha outra.");
  expect(refuse("1800.01", "1800.00", null)).toBe(
    "Faltam só R$ 1.800,00 para completar esta meta.",
  );
  expect(refuse("500.01", "1800.00", "500.00")).toBe(
    "Esse valor é maior que o dinheiro que temos.",
  );
  expect(refuse("10.00", null, "-20.00")).toBe("Esse valor é maior que o dinheiro que temos.");
  expect(refuse("500.00", "500.00", "500.00")).toBeUndefined();
  expect(refuse("9000.00", null, null)).toBeUndefined();
});
