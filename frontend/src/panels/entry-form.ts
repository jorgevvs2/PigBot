import type { Kind, Money, VoucherMonth } from "../api";
import { addMonths, formatReais } from "../format";
import { addMoney, compareMoney, negate } from "../money-input";
import { fold } from "../text";

export const VOUCHER_METHOD = "Alelo";
export const VOUCHER_CATEGORY = "Mercado";

/** What is in the fields, as the person sees it. */
export interface EntryForm {
  kind: Kind;
  amount: string;
  description: string;
  category: string;
  method: string;
  /** "" is the family, and null is somebody new, with the name in newPerson. */
  person: string | null;
  newPerson: string;
  date: string;
  total: string;
  paidBefore: string;
}

export const emptyForm = (today: string): EntryForm => ({
  kind: "single",
  amount: "0.00",
  description: "",
  category: "Mercado",
  method: "",
  person: "",
  newPerson: "",
  date: today,
  total: "",
  paidBefore: "0",
});

export const personOf = (form: EntryForm): string | null =>
  (form.person ?? form.newPerson.trim()) || null;

const isIncome = (form: EntryForm) => form.kind === "income" || form.kind === "fixed_income";

export type Field = keyof EntryForm;
export type Errors = Partial<Record<Field, string>>;

/** Gives the balance of the voucher only when it has to be checked, as in a new purchase. */
export function validateEntry(form: EntryForm, vale: VoucherMonth | null): Errors {
  const errors: Errors = {};
  if (compareMoney(form.amount, "0.00") <= 0) errors.amount = "Escreva quanto foi.";
  if (!form.description.trim()) errors.description = "Escreva o que foi, para achar depois.";
  if (!form.date) errors.date = "Escreva quando foi.";
  if (isIncome(form)) return errors;

  if (!form.method) errors.method = "Escolha como pagou.";
  if (form.person === null && !form.newPerson.trim()) {
    errors.newPerson = "Escreva o nome da pessoa.";
  }
  if (form.method === VOUCHER_METHOD) {
    if (form.category !== VOUCHER_CATEGORY) {
      errors.category = "O Alelo só vale para alimentação. Troque a categoria ou o cartão.";
    } else if (vale && compareMoney(form.amount, vale.balance) > 0) {
      errors.amount = `O Alelo tem ${formatReais(vale.balance)}. Use outro cartão ou um valor menor.`;
    }
  }
  if (form.kind === "installment") {
    const [total, paid] = [Number(form.total), Number(form.paidBefore)];
    if (!Number.isInteger(total) || total < 1 || total > 120) {
      errors.total = "Escreva de 1 a 120 vezes.";
    } else if (!Number.isInteger(paid) || paid < 0 || paid >= total) {
      errors.paidBefore = "As já pagas precisam ser menos que o total.";
    }
  }
  return errors;
}

/** What the money becomes with a new entry, or null when it does not count in this month alone. */
export function previewAfter(
  form: EntryForm,
  money: Money,
  vale: VoucherMonth | null,
  today: string,
): { label: string; amount: string } | null {
  if (!form.date) return null;
  const paid = form.kind === "installment" ? Number(form.paidBefore) || 0 : 0;
  if (addMonths(form.date.slice(0, 7), paid) !== money.month) return null;
  if (isIncome(form)) {
    if (form.date > today) return null;
    return { label: "Com ele, vamos ter", amount: addMoney(money.balance, form.amount) };
  }
  if (form.method === VOUCHER_METHOD) {
    if (!vale) return null;
    return {
      label: "Depois dele, o Alelo fica com",
      amount: addMoney(vale.balance, negate(form.amount)),
    };
  }
  const ours = form.person === "";
  return {
    label: "Depois dele, vamos ter",
    amount: ours ? addMoney(money.balance, negate(form.amount)) : money.balance,
  };
}

const HINTS: Record<string, string> = {
  Mercado: "mercado feira padaria hortifruti açougue fruta pão leite",
  Transporte: "gasolina uber táxi ônibus posto estacionamento passagem carro",
  Lazer: "pizza cinema bar jantar almoço lanche hambúrguer show jogo sorvete café",
  Pets: "ração veterinário petshop areia petisco",
  Saúde: "farmácia remédio médico dentista consulta",
  Casa: "aluguel luz água energia internet gás limpeza",
};
const WORDS = Object.entries(HINTS).map(
  ([category, words]) => [category, fold(words).split(" ")] as const,
);

/** The category that the description suggests. */
export function guessCategory(text: string): string | null {
  const typed = fold(text)
    .split(/\s+/)
    .filter((word) => word.length > 2);
  const similar = (word: string, hint: string) =>
    word === hint ||
    (word.length > 3 && hint.startsWith(word)) ||
    (hint.length > 4 && word.startsWith(hint));
  const found = WORDS.find(([, hints]) =>
    typed.some((word) => hints.some((hint) => similar(word, hint))),
  );
  return found?.[0] ?? null;
}
