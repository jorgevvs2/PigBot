import type { Card, CardColor, Invoice, MonthData, VoucherMonth } from "../api";
import { formatReais, nameOfMonth } from "../format";
import { dayOf, invoiceShort, invoiceText } from "../panels/due-text";
import type { Status } from "../ui/StatusPill";

export const VOUCHER = "Alelo";

/** What the drawings of a card show, be it a credit card or the food voucher. */
export interface CardView {
  /** The payment method, or "Alelo". */
  id: string;
  name: string;
  color: CardColor;
  voucher: boolean;
  status: Status | null;
  /** After the status: "Fecha em 5 dias, dia 23". */
  text: string;
  detail: string;
  /** For a card behind another one: "Aberta, fecha em 5 dias". */
  short: string;
  progress: number | null;
  caption: string;
  amount: string;
  invoice: Invoice | null;
}

function emptyInvoice(card: Card, month: string): Invoice {
  return {
    card: card.payment_method,
    month,
    status: null,
    closes_on: null,
    due_on: null,
    paid_on: null,
    progress: null,
    total: "0.00",
    ours: "0.00",
    others: "0.00",
    entries: [],
  };
}

function detailOf(invoice: Invoice, card: Card, today: string): string {
  const { status, closes_on, due_on } = invoice;
  if (status === "paid") return card.closing_day ? `Próxima fecha dia ${card.closing_day}` : "";
  if (status === "open") return due_on ? `Vence ${dayOf(due_on, today)}` : "";
  return closes_on ? `Fechou ${dayOf(closes_on, today)}` : "";
}

export function viewOfCard(card: Card, month: string, data: MonthData): CardView {
  const invoice =
    data.invoices.find((one) => one.card === card.payment_method) ?? emptyInvoice(card, month);
  return {
    id: card.payment_method,
    name: card.name,
    color: card.color,
    voucher: false,
    status: invoice.status,
    text: invoiceText(invoice, data.today),
    detail: detailOf(invoice, card, data.today),
    short: invoiceShort(invoice, data.today),
    progress: invoice.status === "open" ? invoice.progress : null,
    caption: `Fatura de ${nameOfMonth(month)}`,
    amount: invoice.total,
    invoice,
  };
}

function viewOfVoucher(vale: VoucherMonth): CardView {
  const verb = vale.credit_received ? "caiu" : "cai";
  return {
    id: VOUCHER,
    name: "Alelo",
    color: "green",
    voucher: true,
    status: "voucher",
    text: `Crédito ${verb} no dia ${vale.credit_day}`,
    detail: "Só para alimentação",
    short: "Saldo do vale",
    progress: null,
    caption: "Saldo do vale",
    amount: vale.balance,
    invoice: null,
  };
}

/** The active cards, and the inactive ones that still have an invoice in the month. */
export function viewsOf(cards: Card[], month: string, data: MonthData): CardView[] {
  const views = cards
    .filter(
      (card) =>
        !card.inactive_since ||
        data.invoices.some((i) => i.card === card.payment_method && i.entries.length > 0),
    )
    .map((card) => viewOfCard(card, month, data));
  return data.vale ? [...views, viewOfVoucher(data.vale)] : views;
}

export const nameOfCard = (cards: Card[], method: string | null): string =>
  cards.find((card) => card.payment_method === method)?.name ?? method ?? "";

/** For screen readers. */
export function describe(view: CardView): string {
  if (view.voucher) return `Alelo, vale-alimentação, saldo de ${formatReais(view.amount)}`;
  return `${view.name}, fatura de ${formatReais(view.amount)}, ${view.short}`;
}
