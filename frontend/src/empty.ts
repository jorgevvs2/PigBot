import type { Card, Entry, MonthData } from "./api";

/** Nobody recorded anything yet. An empty month of a used account is something else. */
export const isBrandNew = (month: MonthData, entries: Entry[], cards: Card[]): boolean =>
  !entries.length && !cards.length && !month.vale;
