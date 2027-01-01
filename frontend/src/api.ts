import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { showToast } from "./components/Toast";
import { DEMO, demoFetch } from "./demo";
import { today } from "./format";

export type Kind =
  | "single"
  | "installment"
  | "fixed"
  | "income"
  | "fixed_income"
  | "contribution"
  | "opening_balance"
  | "investment"
  | "redemption"
  | "yield";

export const KIND_LABELS: Record<Kind, string> = {
  single: "Gasto único",
  installment: "Parcelado",
  fixed: "Fixo",
  income: "Receita",
  fixed_income: "Receita fixa",
  contribution: "Aporte",
  opening_balance: "Saldo inicial",
  investment: "Aplicação",
  redemption: "Resgate",
  yield: "Rendimento",
};

const among = (kinds: Kind[]) => (kind: Kind) => kinds.includes(kind);
export const isExpense = among(["single", "installment", "fixed"]);
export const isIncome = among(["income", "fixed_income"]);
export const isSaving = among(["contribution", "opening_balance"]);
export const isInvestment = among(["investment", "redemption", "yield"]);

export interface User {
  username: string;
  display_name: string;
}

export interface EntryData {
  kind: Kind;
  description: string;
  category: string;
  payment_method: string | null;
  amount: string;
  start_month: string;
  day: number;
  total_months: number | null;
  paid_before: number;
  person: string | null;
  /** When it happened, if it is known and not the due date. */
  occurred_on: string | null;
}

export interface Entry extends EntryData {
  id: string;
  last_month: string | null;
  settled_count: number;
}

export interface Occurrence {
  entry_id: string;
  kind: Kind;
  description: string;
  category: string;
  payment_method: string | null;
  amount: string;
  due_date: string;
  /** Null for a card purchase of which only the invoice is known. */
  occurred_on: string | null;
  installment: number | null;
  total_months: number | null;
  person: string | null;
  settled: boolean;
  reimbursed: boolean;
  created_at: string;
}

/**
 * The last ones to happen come first. At the end, those still to happen and the card purchases of
 * which only the invoice is known.
 */
export function latestFirst(occurrences: Occurrence[], today: string): Occurrence[] {
  const happened = (o: Occurrence) => o.occurred_on !== null && o.occurred_on <= today;
  const date = (o: Occurrence) => o.occurred_on ?? o.due_date;
  return [...occurrences].sort(
    (a, b) =>
      Number(happened(b)) - Number(happened(a)) ||
      date(b).localeCompare(date(a)) ||
      Date.parse(b.created_at) - Date.parse(a.created_at),
  );
}

export interface Summary {
  month: string;
  income: string;
  income_received: string;
  expenses: string;
  fixed: string;
  installments: string;
  single: string;
  expenses_paid: string;
  contributions: string;
  contributions_done: string;
  to_pay: string;
  to_receive: string;
  forecast_balance: string;
  actual_balance: string;
  savings_rate: string | null;
  third_party: string;
  third_party_received: string;
  third_party_pending: string;
  third_party_fronted: string;
  investments: string;
  redemptions: string;
}

export interface YearMonth extends Summary {
  invested: string;
}

export interface Voucher {
  opening: string;
  credit: string;
  credit_received: boolean;
  credit_day: number;
  spent: string;
  paid: string;
  available: string;
  forecast: string;
}

export interface VoucherConfig {
  start_month: string;
  opening_balance: string;
  monthly_credit: string;
  credit_day: number;
}

export interface CardDates {
  payment_method: string;
  name: string;
  bank: string;
  color: string;
  closing_day: number | null;
  due_day: number | null;
}

export interface PaymentTotal {
  payment_method: string;
  count: number;
  spent: string;
  third_party: string;
  total: string;
}

export interface CategoryTotal {
  category: string;
  spent: string;
  limit: string | null;
}

export interface MonthData {
  summary: Summary;
  occurrences: Occurrence[];
  categories: CategoryTotal[];
  payments: PaymentTotal[];
  people: { person: string; count: number; total: string; pending: string }[];
  voucher: Voucher | null;
  saved: string;
  invested: string;
  initial_investment: string;
}

export interface Goal {
  category: string;
  name: string;
  target: string | null;
  initial: string;
  saved: string;
}

export interface Goals {
  goals: Goal[];
  without_goal: string;
  total: string;
  completed: number;
}

export interface Options {
  kinds: { value: Kind; label: string; categories: string[] }[];
  payment_methods: string[];
  people: string[];
  goal_names: Record<string, string>;
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

function errorMessage(body: unknown): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail[0]?.type === "value_error") {
    return String(detail[0].msg).replace("Value error, ", "");
  }
  return Array.isArray(detail)
    ? "Confira os campos preenchidos."
    : "O servidor não respondeu como esperado. Tente de novo.";
}

/** Sends a JSON file as it is, or anything else as JSON. */
async function call(method: string, path: string, body?: unknown): Promise<Response> {
  let response: Response;
  try {
    response = DEMO
      ? await demoFetch(method, path)
      : await fetch(`/api/${path}`, {
          method,
          headers: body === undefined ? undefined : { "Content-Type": "application/json" },
          body: body === undefined || body instanceof Blob ? body : JSON.stringify(body),
        });
  } catch {
    throw new ApiError(0, "Sem conexão com o servidor.");
  }
  if (!response.ok) {
    throw new ApiError(response.status, errorMessage(await response.json().catch(() => null)));
  }
  return response;
}

export async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await call(method, path, body);
  return response.status === 204 ? (undefined as T) : response.json();
}

export async function downloadBackup() {
  const content = await (await call("GET", "backup")).blob();
  const link = document.createElement("a");
  link.href = URL.createObjectURL(content);
  link.download = `PigBot_financas_backup_${today()}.json`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
}

export function useGet<T>(path: string, { cached = true } = {}) {
  return useQuery<T, ApiError>({
    queryKey: [path],
    queryFn: () => request<T>("GET", path),
    placeholderData: (previous) => previous,
    gcTime: cached ? undefined : 0,
  });
}

interface Change {
  method: "POST" | "PUT" | "DELETE";
  path: string;
  body?: unknown;
}

/** Any change can affect every total, so everything on screen is fetched again. */
export function useChange() {
  const client = useQueryClient();
  return useMutation<unknown, ApiError, Change>({
    mutationFn: ({ method, path, body }) => request(method, path, body),
    // In the demo every change is refused, and the message in the list may be off screen.
    onError: (error) => DEMO && showToast(error.message, "error"),
    // Not awaited: the caller must be able to close its form before the data reloads.
    onSettled: () => void client.invalidateQueries(),
  });
}
