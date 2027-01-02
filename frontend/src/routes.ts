import { DEMO, DEMO_MONTHS } from "./demo";
import { currentMonth } from "./format";
import type { IconName } from "./ui/icons";

export type Page = "" | "movimentacoes" | "cartoes" | "metas" | "ano";

interface PageInfo {
  path: Page;
  name: string;
  /** For the menu of the phone. */
  shortName?: string;
  icon: IconName;
  activeIcon?: IconName;
}

export const PAGES: PageInfo[] = [
  { path: "", name: "Início", icon: "inicio", activeIcon: "inicioC" },
  {
    path: "movimentacoes",
    name: "Movimentações",
    shortName: "Movimentos",
    icon: "movimentacoes",
  },
  { path: "cartoes", name: "Cartões", icon: "cartoes", activeIcon: "cartoesC" },
  { path: "metas", name: "Metas", icon: "metas" },
  { path: "ano", name: "Ano", icon: "ano" },
];

/** Sections of the old addresses, "/mes/2026-10/lancamentos", and the page that has them now. */
const OLD_SECTIONS = new Map([
  ["lancamentos", "movimentacoes"],
  ["calendario", "movimentacoes"],
  ["receitas", "movimentacoes?aba=receitas"],
  ["reembolsos", "cartoes"],
  ["investimentos", "metas"],
  ["cartoes", "cartoes"],
  ["metas", "metas"],
  ["ano", "ano"],
]);

export function redirectOf(section: string): string | null {
  return OLD_SECTIONS.get(section) ?? null;
}

/** The demo only has the months of its recording. */
export function isShownMonth(month: string, demo = DEMO): boolean {
  if (!/^20\d\d-(0[1-9]|1[0-2])$/.test(month)) return false;
  return !demo || (month >= DEMO_MONTHS.first && month <= DEMO_MONTHS.last);
}

/** Cards, goals and year keep the month in "?mes=", left out when it is the current one. */
export function pathOf(month: string, page: Page, query?: URLSearchParams): string {
  const params = new URLSearchParams(query);
  params.delete("mes");
  let path = `/mes/${month}`;
  if (page === "movimentacoes") path += `/${page}`;
  else if (page !== "") {
    path = `/${page}`;
    if (month !== currentMonth()) params.set("mes", month);
  }
  return params.size ? `${path}?${params}` : path;
}

export const pathOfCard = (month: string, card: string) =>
  pathOf(month, "cartoes").replace("/cartoes", `/cartoes/${encodeURIComponent(card)}`);

export function pageOf(pathname: string): Page | null {
  const [first, second, third] = pathname.split("/").filter(Boolean);
  if (first === "mes") return third === "movimentacoes" ? third : second && !third ? "" : null;
  return PAGES.find(({ path }) => path === first && path !== "movimentacoes")?.path ?? null;
}

/** The month being viewed, so the menu keeps it. */
export function monthOf(pathname: string, search: string): string {
  const inPath = /^\/mes\/([^/]+)/.exec(pathname)?.[1];
  const month = inPath ?? new URLSearchParams(search).get("mes") ?? "";
  return isShownMonth(month) ? month : currentMonth();
}

/** Where "/mes/:month/:section" of the old site is now, with its query. */
export function newAddressOf(month: string, section: string, search: string): string {
  const shown = isShownMonth(month) ? month : currentMonth();
  const [page, extra] = (redirectOf(section) ?? "").split("?");
  const query = new URLSearchParams(search);
  for (const [name, value] of new URLSearchParams(extra)) query.set(name, value);
  return pathOf(shown, page as Page, query);
}
