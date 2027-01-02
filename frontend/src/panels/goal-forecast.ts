import { addMonths, formatMoney, formatReais, monthAndYear } from "../format";
import { compareMoney } from "../money-input";
import { plural } from "../text";

const cents = (value: string) => Math.round(Number(value) * 100);

/** When the goal is ready, while the person types. Empty when there is nothing to say. */
export function forecastText(remaining: string, monthly: string, month: string): string {
  if (cents(remaining) <= 0) return "Meta completa. Conseguimos!";
  if (cents(monthly) <= 0) return "";
  const months = Math.ceil(cents(remaining) / cents(monthly));
  // Centuries away: the date would not help anyone.
  if (months > 1200) return "";
  const ready = monthAndYear(addMonths(month, months));
  return `Guardando ${formatReais(monthly)} por mês, fica pronta em ${ready}, daqui a ${plural(months, "mês", "meses")}.`;
}

/** Why this amount can not be saved. Null stands for no limit. */
export function refusalToSave(
  amount: string,
  remaining: string | null,
  available: string | null,
): string | undefined {
  if (compareMoney(amount, "0.00") <= 0) return "Escreva um valor para guardar.";
  if (remaining !== null) {
    if (compareMoney(remaining, "0.00") <= 0) return "Esta meta já está completa. Escolha outra.";
    if (compareMoney(amount, remaining) > 0)
      return `Faltam só ${formatMoney(remaining)} para completar esta meta.`;
  }
  if (available !== null && compareMoney(amount, available) > 0)
    return "Esse valor é maior que o dinheiro que temos.";
}
