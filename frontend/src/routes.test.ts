import { afterEach, beforeEach, expect, test, vi } from "vitest";
import {
  isShownMonth,
  monthOf,
  newAddressOf,
  pageOf,
  PAGES,
  pathOf,
  redirectOf,
} from "./routes";

beforeEach(() => void vi.useFakeTimers().setSystemTime(new Date(2026, 9, 18)));
afterEach(() => void vi.useRealTimers());

test.each([
  ["lancamentos", "movimentacoes"],
  ["calendario", "movimentacoes"],
  ["receitas", "movimentacoes?aba=receitas"],
  ["reembolsos", "cartoes"],
  ["investimentos", "metas"],
  ["cartoes", "cartoes"],
  ["metas", "metas"],
  ["ano", "ano"],
])("old address %s goes to %s", (old, next) => expect(redirectOf(old)).toBe(next));

test.each(["", "movimentacoes", "nada", "toString"])("%j is not an old address", (section) =>
  expect(redirectOf(section)).toBeNull(),
);

test.each([
  ["", "/mes/2026-10"],
  ["movimentacoes", "/mes/2026-10/movimentacoes"],
  ["cartoes", "/cartoes"],
  ["metas", "/metas"],
  ["ano", "/ano"],
] as const)("the address of %j in the current month", (page, path) =>
  expect(pathOf("2026-10", page)).toBe(path),
);

test("pages without a month in the path keep another month in the query", () => {
  expect(pathOf("2026-09", "cartoes")).toBe("/cartoes?mes=2026-09");
  expect(pathOf("2026-09", "movimentacoes")).toBe("/mes/2026-09/movimentacoes");
});

test.each(PAGES.map(({ path }) => path))("page and month of %j survive the address", (page) => {
  for (const month of ["2026-10", "2025-03"]) {
    const [pathname = "", search = ""] = pathOf(month, page).split("?");
    expect(pageOf(pathname)).toBe(page);
    expect(monthOf(pathname, `?${search}`)).toBe(month);
  }
});

test("an open card belongs to the cards, and bad months become the current one", () => {
  expect(pageOf("/cartoes/Mercado%20Pago")).toBe("cartoes");
  expect(pageOf("/nada")).toBeNull();
  expect(monthOf("/mes/2026-13", "")).toBe("2026-10");
  expect(monthOf("/metas", "?mes=abc")).toBe("2026-10");
});

test.each([
  ["2026-09", "lancamentos", "?pagamento=Ita%C3%BA", "/mes/2026-09/movimentacoes?pagamento=Ita%C3%BA"],
  ["2026-09", "receitas", "?x=1", "/mes/2026-09/movimentacoes?x=1&aba=receitas"],
  ["2026-10", "cartoes", "", "/cartoes"],
  ["2026-09", "reembolsos", "?x=1", "/cartoes?x=1&mes=2026-09"],
  ["2026-99", "metas", "", "/metas"],
  ["2026-09", "nada", "", "/mes/2026-09"],
])("old address of %s, %s%s", (month, section, search, next) =>
  expect(newAddressOf(month, section, search)).toBe(next),
);

test("the demo only has the months of its recording", () => {
  const shown = ["2024-12", "2025-01", "2027-12", "2028-01"].map((m) => isShownMonth(m, true));
  expect(shown).toEqual([false, true, true, false]);
  expect(isShownMonth("2028-01", false)).toBe(true);
});
