import { isExpense, isIncome, type Card, type Movement, type VoucherMonth } from "../../api";
import { nameOfCard } from "../../cards/view";
import { dateInMonth, dayAndMonth, daysBetween } from "../../format";
import { capital } from "../../ui/MonthBar";
import { onCard, VOUCHER } from "./filters";

const WEEK = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"];
const CREDIT = "voucher-credit";

export const dayOfMonth = (date: string) => Number(date.slice(8));

/** The day in which it appears. Of some card purchases only the invoice is known. */
export function dateOf(m: Movement, month: string): string {
  const date = m.charged_on ?? m.due_date;
  return date.startsWith(month) ? date : dateInMonth(month, dayOfMonth(date));
}

/** "Hoje" and "domingo", or only the day of the week. */
export function dayName(date: string, today: string): [string, string] {
  const week = WEEK[new Date(`${date}T00:00:00Z`).getUTCDay()]!;
  const near = { "0": "Hoje", "-1": "Ontem", "1": "Amanhã" }[String(daysBetween(today, date))];
  return near ? [near, week] : [capital(week), ""];
}

/** The credit of the voucher comes alone and is not an entry, but is in the list as one. */
export function creditOf(vale: VoucherMonth, month: string): Movement {
  const date = dateInMonth(month, vale.credit_day);
  return {
    entry_id: CREDIT,
    kind: "fixed_income",
    description: "Crédito do vale",
    category: "Vale",
    payment_method: VOUCHER,
    amount: vale.credit,
    due_date: date,
    occurred_on: date,
    installment: null,
    total_months: null,
    person: null,
    settled: vale.credit_received,
    reimbursed: false,
    created_at: "",
    settle_month: month,
    charged_on: date,
  };
}
export const isCredit = (m: Movement) => m.entry_id === CREDIT;

function howPaid(m: Movement, cards: Card[]): string {
  const method = m.payment_method;
  if (method === "Dinheiro") return "em dinheiro";
  if (method === "Transferência") return "por transferência";
  if (method === "Débito" || method === "Boleto") return `no ${method.toLowerCase()}`;
  return method && method !== "Outro" ? `no ${nameOfCard(cards, method)}` : "";
}

export function detailOf(m: Movement, cards: Card[]): string {
  if (isCredit(m) || m.kind === "fixed_income") return "Entra sozinho todo mês";
  if (m.kind === "income") return "Dinheiro extra, adicionado à mão";
  if (m.kind === "contribution") return `Guardado em ${m.category}`;
  if (m.person) return "Para outra pessoa, não sai do nosso dinheiro";
  return [m.category, howPaid(m, cards)].filter(Boolean).join(", ");
}

export function stateOf(m: Movement, today: string): string {
  if (isIncome(m.kind)) {
    if (!m.settled) return "Ainda vai cair";
    return m.kind === "income" ? "Recebido" : "Caiu";
  }
  if (!isExpense(m.kind)) return "Guardado";
  if (m.person) return m.reimbursed ? `${m.person} já pagou` : `${m.person} vai pagar`;
  if (onCard(m)) return m.settled ? "Fatura paga" : "Na fatura";
  if (m.settled) return "Pago";
  const date = m.charged_on ?? m.due_date;
  return date < today ? "Falta pagar" : `Vence dia ${dayOfMonth(date)}`;
}

/** Why it counted, or not, in the money of the month. */
export function reasonOf(m: Movement, cards: Card[], today: string): string {
  const day = `no dia ${dayOfMonth(m.charged_on ?? m.due_date)}`;
  if (isCredit(m)) {
    return m.settled
      ? `Entrou no vale ${day}. Ele fica separado do dinheiro que temos.`
      : `Entra no vale ${day}. Ele fica separado do dinheiro que temos.`;
  }
  if (isIncome(m.kind)) {
    return m.settled
      ? `Entrou no dinheiro que temos ${day}.`
      : `Ainda não caiu. Entra na conta ${day}.`;
  }
  if (m.kind === "contribution") {
    return `Guardado ${day}. Saiu do dinheiro que temos e continua sendo nosso.`;
  }
  const part = m.installment ? `Parcela ${m.installment} de ${m.total_months}. ` : "";
  return part + paymentOf(m, cards, today, day, Boolean(part));
}

function paymentOf(m: Movement, cards: Card[], today: string, day: string, part: boolean): string {
  if (m.payment_method === VOUCHER) {
    return `Paga ${day} com o Alelo. Saiu do vale, e não do dinheiro que temos.`;
  }
  const how = howPaid(m, cards);
  if (onCard(m)) {
    const card = nameOfCard(cards, m.payment_method);
    const due = `que ${m.settled ? "já foi paga" : `vence em ${dayAndMonth(m.due_date)}`}`;
    if (!m.charged_on) {
      return `Data da compra não informada. Está na fatura do cartão ${card} ${due}.`;
    }
    if (part) return `Está na fatura do cartão ${card} ${due}.`;
    const verb = m.kind === "fixed" ? "Cobrada" : "Comprada";
    return `${verb} ${day} no cartão ${card}. Está na fatura ${due}.`;
  }
  const place = how && `, ${how}`;
  if (m.settled) return `Paga ${day}${place}.`;
  const verb = (m.charged_on ?? m.due_date) < today ? "Venceu" : "Vence";
  const counts = m.person ? "Não sai do nosso dinheiro" : "O valor já conta no que saiu";
  return `${verb} ${day}${place}. ${counts}.`;
}
