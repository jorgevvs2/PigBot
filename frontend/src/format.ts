import { DEMO, DEMO_TODAY } from "./demo";
import { roundMoney } from "./money-input";

const currency = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
const monthName = new Intl.DateTimeFormat("pt-BR", { month: "long", timeZone: "UTC" });

/** Amounts travel as strings. Numbers are used only to display them. */
export function formatMoney(value: string): string {
  return currency.format(Number(value));
}

/** Turns "1.234,56" into "1234.56". Returns null when it is not a valid amount. */
export function parseMoney(text: string): string | null {
  const clean = text.replace(/^\s*R\$/, "").trim();
  if (/^\d{1,3}(\.\d{3})+(,\d{1,2})?$/.test(clean) || /^\d+(,\d{1,2})?$/.test(clean)) {
    return clean.replaceAll(".", "").replace(",", ".");
  }
  return /^\d+\.\d{1,2}$/.test(clean) ? clean : null;
}

export function toMoneyInput(value: string): string {
  return value.replace(".", ",");
}

export function currentMonth(): string {
  if (DEMO) return DEMO_TODAY.slice(0, 7);
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

export function today(): string {
  if (DEMO) return DEMO_TODAY;
  return `${currentMonth()}-${String(new Date().getDate()).padStart(2, "0")}`;
}

function monthIndex(month: string): number {
  return Number(month.slice(0, 4)) * 12 + Number(month.slice(5, 7)) - 1;
}

export function addMonths(month: string, count: number): string {
  const index = monthIndex(month) + count;
  return `${Math.floor(index / 12)}-${String((index % 12) + 1).padStart(2, "0")}`;
}

export function monthsBetween(start: string, end: string): number {
  return monthIndex(end) - monthIndex(start);
}

export function nameOfMonth(month: string): string {
  return monthName.format(new Date(`${month}-01T00:00:00Z`));
}

export function monthAndYear(month: string): string {
  return `${nameOfMonth(month)} de ${month.slice(0, 4)}`;
}

/** Adds amounts in cents, only to show totals of what is on screen. */
export function sumMoney(values: string[]): string {
  const cents = values.reduce((total, value) => total + Math.round(Number(value) * 100), 0);
  return (cents / 100).toFixed(2);
}

/** "2026-12-05" becomes "5 de dez". */
export function dayAndMonth(date: string): string {
  return `${Number(date.slice(8))} de ${nameOfMonth(date.slice(0, 7)).slice(0, 3)}`;
}

/** Every date of the month, and how many days of the first week (from Monday) come before it. */
export function calendarOf(month: string): { blanks: number; days: string[] } {
  const [year, number] = [Number(month.slice(0, 4)), Number(month.slice(5, 7))];
  const length = new Date(Date.UTC(year, number, 0)).getUTCDate();
  return {
    blanks: (new Date(Date.UTC(year, number - 1, 1)).getUTCDay() + 6) % 7,
    days: Array.from({ length }, (_, i) => `${month}-${String(i + 1).padStart(2, "0")}`),
  };
}

/** What the screens show: whole reais, as in "R$ 1.460" and "− R$ 200". */
export function formatReais(value: string): string {
  const whole = roundMoney(value);
  const reais = Number(whole.replace("-", "")).toLocaleString("pt-BR");
  return `${whole.startsWith("-") ? "− " : ""}R$\u00a0${reais}`;
}

export function daysBetween(start: string, end: string): number {
  return Math.round((Date.parse(end) - Date.parse(start)) / 86_400_000);
}

/** The day in the month, or the last one of a shorter month. */
export function dateInMonth(month: string, day: number): string {
  const last = new Date(Number(month.slice(0, 4)), Number(month.slice(5, 7)), 0).getDate();
  return `${month}-${String(Math.min(day, last)).padStart(2, "0")}`;
}
