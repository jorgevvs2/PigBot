import type { Movement } from "../../api";
import { formatReais } from "../../format";
import { dayTotals } from "./filters";

/** "Saiu R$ 110", "Entrou R$ 300", or both. */
export function dayText(items: Movement[], coming: boolean, voucher: boolean): string {
  const totals = dayTotals(items, voucher);
  const out = voucher ? "Usamos" : coming ? "Vai sair" : "Saiu";
  const parts = [
    Number(totals.out) > 0 && `${out} ${formatReais(totals.out)}`,
    Number(totals.in) > 0 && `${coming ? "Vai entrar" : "Entrou"} ${formatReais(totals.in)}`,
  ];
  return parts.filter(Boolean).join(". ");
}
