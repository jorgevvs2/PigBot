import { expect, test } from "vitest";
import type { Bill, Invoice } from "../api";
import { dueText, invoiceShort, invoiceText } from "./due-text";

const TODAY = "2026-10-18";
const bill = (part: Partial<Bill>) =>
  ({ due_on: null, paid: false, paid_on: null, late: false, ...part }) as Bill;
const invoice = (part: Partial<Invoice>) =>
  ({ status: null, closes_on: null, due_on: null, paid_on: null, ...part }) as Invoice;

test.each([
  [{ due_on: "2026-10-16", late: true }, "Venceu dia 16"],
  [{ due_on: "2026-09-16", late: true }, "Venceu dia 16 de setembro"],
  [{ due_on: "2026-10-22" }, "Vence em 4 dias, dia 22"],
  [{ due_on: "2026-10-19" }, "Vence amanhã, dia 19"],
  [{ due_on: "2026-10-18" }, "Vence hoje"],
  [{ due_on: "2026-10-05", paid: true, paid_on: "2026-10-05" }, "Paga no dia 5"],
  [{ due_on: "2026-10-05", paid: true }, "Paga"],
  [{}, "Informe o fechamento e o vencimento"],
])("a bill with %o says %s", (part, text) => expect(dueText(bill(part), TODAY)).toBe(text));

test.each<[Partial<Invoice>, string, string]>([
  [
    { status: "open", closes_on: "2026-10-23", due_on: "2026-10-30" },
    "Fecha em 5 dias, dia 23",
    "Aberta, fecha em 5 dias",
  ],
  [{ status: "open", closes_on: "2026-10-18" }, "Fecha hoje", "Aberta, fecha hoje"],
  [
    { status: "closed", due_on: "2026-10-22" },
    "Vence em 4 dias, dia 22",
    "Fechada, vence em 4 dias",
  ],
  [{ status: "closed", due_on: "2026-10-10" }, "Venceu dia 10", "Fechada, venceu dia 10"],
  [
    { status: "late", due_on: "2026-10-15" },
    "Venceu há 3 dias, dia 15",
    "Atrasada, venceu há 3 dias",
  ],
  [
    { status: "late", due_on: "2026-10-17" },
    "Venceu há 1 dia, dia 17",
    "Atrasada, venceu há 1 dia",
  ],
  [{ status: "paid", paid_on: "2026-10-14" }, "Paga no dia 14", "Paga no dia 14"],
  [{ status: "paid", paid_on: "2026-10-18" }, "Paga hoje, dia 18", "Paga hoje"],
  [{ status: "paid" }, "Paga", "Paga"],
  [{}, "Informe o fechamento e o vencimento", "Sem datas"],
])("an invoice with %o says %s", (part, text, short) => {
  expect(invoiceText(invoice(part), TODAY)).toBe(text);
  expect(invoiceShort(invoice(part), TODAY)).toBe(short);
});
