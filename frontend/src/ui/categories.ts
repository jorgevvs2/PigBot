import type { IconName } from "./icons";
import { fold } from "../text";

interface Look {
  /** The class that has its color: "cat-" and this. */
  color: string;
  icon: IconName;
}

const LOOKS: Record<string, Look> = {
  Casa: { color: "casa", icon: "casa" },
  Mercado: { color: "mercado", icon: "mercado" },
  Transporte: { color: "transporte", icon: "transporte" },
  Lazer: { color: "lazer", icon: "lazer" },
  Pets: { color: "pets", icon: "pets" },
  Saúde: { color: "saude", icon: "saude" },
  Educação: { color: "outras", icon: "educacao" },
  Outras: { color: "outras", icon: "pontos" },
  Salário: { color: "dinheiro", icon: "dinheiro" },
  Dinheiro: { color: "dinheiro", icon: "dinheiro" },
  Pessoa: { color: "pessoa", icon: "pessoa" },
  Vale: { color: "vale", icon: "vale" },
  Meta: { color: "meta", icon: "metas" },
};

export const lookOf = (category: string): Look => LOOKS[category] ?? LOOKS.Meta!;

/** The ones of the quick entry. Charts also show the others when they have something. */
export const MAIN_CATEGORIES = ["Casa", "Mercado", "Transporte", "Lazer", "Pets", "Saúde"];
export const EXPENSE_CATEGORIES = [...MAIN_CATEGORIES, "Educação", "Outras"];

const BILL_ICONS: [RegExp, IconName][] = [
  [/energia|\bluz\b/, "energia"],
  [/\bagua\b/, "agua"],
  [/internet|wi-?fi/, "internet"],
  [/academia/, "academia"],
  [/streaming|\btv\b/, "tv"],
];

/** A better icon than the one of its category, when the name says what it is. */
export const iconOfBill = (name: string): IconName | undefined =>
  BILL_ICONS.find(([words]) => words.test(fold(name)))?.[1];
