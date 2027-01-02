import { isExpense, isIncome, type Kind, type Movement } from "../../api";
import { addMoney } from "../../money-input";
import { fold } from "../../text";

export const TABS = ["tudo", "receitas", "alelo"] as const;
export type Tab = (typeof TABS)[number];

export const KINDS = [
  { value: "single", label: "Gasto único" },
  { value: "fixed", label: "Fixo" },
  { value: "installment", label: "Parcelado" },
  { value: "income", label: "Dinheiro extra" },
] as const satisfies { value: Kind; label: string }[];

export const STATES = [
  { value: "pago", label: "Pago" },
  { value: "fatura", label: "Na fatura" },
  { value: "receber", label: "Falta receber" },
] as const;
export type State = (typeof STATES)[number]["value"];

export interface Filters {
  kinds: (typeof KINDS)[number]["value"][];
  methods: string[];
  categories: string[];
  states: State[];
}
export const NO_FILTERS: Filters = { kinds: [], methods: [], categories: [], states: [] };

export const VOUCHER = "Alelo";
/** Every other payment method is a card. */
export const PLAIN_METHODS = ["Pix", "Débito", "Dinheiro", "Boleto", "Transferência"];
export const onCard = (m: Movement) =>
  isExpense(m.kind) &&
  m.payment_method !== null &&
  ![...PLAIN_METHODS, VOUCHER, "Outro"].includes(m.payment_method);

function inState(m: Movement, state: State): boolean {
  if (!isExpense(m.kind)) return false;
  if (state === "receber") return m.person !== null && !m.reimbursed;
  if (m.person) return false;
  return state === "pago" ? m.settled : onCard(m) && !m.settled;
}

/** Inside a group any option is enough. Between groups, all of them must pass. */
export function matches(m: Movement, filters: Filters): boolean {
  const { kinds, methods, categories, states } = filters;
  const expense = isExpense(m.kind);
  return (
    (!kinds.length || kinds.some((kind) => kind === m.kind)) &&
    (!methods.length || (expense && methods.includes(m.payment_method ?? ""))) &&
    (!categories.length || (expense && !m.person && categories.includes(m.category))) &&
    (!states.length || states.some((state) => inState(m, state)))
  );
}

/** What a tab shows. In "Tudo" the voucher only appears to who asks for it: it is not our money. */
export function itemsOf(
  movements: Movement[],
  tab: Tab,
  filters: Filters,
  search: string,
): Movement[] {
  const words = fold(search.trim());
  const asked = words !== "" || filters.methods.includes(VOUCHER);
  return movements.filter((m) => {
    const ofVoucher = m.payment_method === VOUCHER;
    const inTab =
      tab === "alelo"
        ? ofVoucher
        : tab === "receitas"
          ? isIncome(m.kind) && !ofVoucher
          : ofVoucher
            ? asked
            : isExpense(m.kind) || isIncome(m.kind) || (m.kind === "contribution" && m.settled);
    const text = fold(`${m.description} ${m.category} ${m.payment_method ?? ""} ${m.person ?? ""}`);
    return inTab && matches(m, filters) && text.includes(words);
  });
}

/** What left and what came. The voucher is counted only on its own. */
export function dayTotals(movements: Movement[], voucher = false): { out: string; in: string } {
  const totals = { out: "0.00", in: "0.00" };
  for (const m of movements) {
    if ((m.payment_method === VOUCHER) !== voucher) continue;
    if (isIncome(m.kind)) totals.in = addMoney(totals.in, m.amount);
    else if (isExpense(m.kind) && (voucher || !m.person)) {
      totals.out = addMoney(totals.out, m.amount);
    }
  }
  return totals;
}

/** The width in the calendar, in pixels. */
export function dotSize(amount: string): number {
  return Math.round(Math.min(46, Math.max(16, 14 + Math.min(Number(amount), 320) * 0.1)));
}

const NAMES = { kinds: "tipo", methods: "pagamento", categories: "categoria", states: "situacao" };
const GROUPS = Object.keys(NAMES) as (keyof Filters)[];

const allowed: Partial<Record<keyof Filters, readonly string[]>> = {
  kinds: KINDS.map(({ value }) => value),
  states: STATES.map(({ value }) => value),
};

export function readFilters(params: URLSearchParams): Filters {
  const read = (group: keyof Filters) =>
    params.getAll(NAMES[group]).filter((value) => allowed[group]?.includes(value) ?? true);
  return Object.fromEntries(GROUPS.map((group) => [group, read(group)])) as unknown as Filters;
}

export function writeFilters(params: URLSearchParams, filters: Filters): URLSearchParams {
  const next = cleared(params);
  for (const group of GROUPS) {
    for (const value of filters[group]) next.append(NAMES[group], value);
  }
  return next;
}

export function cleared(params: URLSearchParams): URLSearchParams {
  const next = new URLSearchParams(params);
  for (const group of GROUPS) next.delete(NAMES[group]);
  return next;
}

export const countOf = (filters: Filters) =>
  GROUPS.reduce((count, group) => count + filters[group].length, 0);

/** Adds the option, or removes it when it was already there. */
export function toggled(filters: Filters, group: keyof Filters, value: string): Filters {
  const before: string[] = filters[group];
  const after = before.includes(value)
    ? before.filter((one) => one !== value)
    : [...before, value];
  return { ...filters, [group]: after };
}
