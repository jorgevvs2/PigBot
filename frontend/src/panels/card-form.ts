import type { CardColor } from "../api";

export interface CardForm {
  name: string;
  bank: string;
  color: CardColor;
  closing: string;
  due: string;
}

export const isDay = (text: string) =>
  /^\d{1,2}$/.test(text) && Number(text) >= 1 && Number(text) <= 31;

export function validateCard(form: CardForm): Partial<Record<keyof CardForm, string>> {
  const errors: ReturnType<typeof validateCard> = {};
  if (!form.name.trim()) errors.name = "Escreva um nome.";
  if (!form.bank.trim()) errors.bank = "Escreva o banco.";
  if (form.closing && !isDay(form.closing)) errors.closing = "Escreva um dia de 1 a 31.";
  if (form.due && !isDay(form.due)) errors.due = "Escreva um dia de 1 a 31.";
  if (form.due && !form.closing) errors.closing = "Informe também o fechamento.";
  if (form.closing && !form.due) errors.due = "Informe também o vencimento.";
  return errors;
}
