import { Link } from "react-router";
import type { CSSProperties } from "react";
import type { Movement, MonthData } from "../api";
import { addMonths, nameOfMonth } from "../format";
import { compareMoney } from "../money-input";
import { CategoryIcon } from "../ui/CategoryIcon";
import { EntryRow } from "../ui/EntryRow";
import { MoneyText } from "../ui/MoneyText";
import { VOUCHER, type CardView } from "./view";

const day = (m: Movement) => (m.charged_on ? `, dia ${Number(m.charged_on.slice(8))}` : "");

function stateOf(m: Movement): string {
  if (m.person) return `De ${m.person}`;
  if (m.installment) return `Parcela ${m.installment} de ${m.total_months}`;
  return m.kind === "fixed" ? "Todo mês" : "";
}

/** The purchases in an invoice. */
export function PurchaseRows({ entries, first = 1 }: { entries: Movement[]; first?: number }) {
  return entries.map((m, index) => (
    <EntryRow
      key={`${m.entry_id}/${m.installment}/${m.settle_month}`}
      icon={<CategoryIcon category={m.person ? "Pessoa" : m.category} />}
      name={m.description}
      detail={`${m.person ? "Para outra pessoa" : m.category}${day(m)}`}
      state={stateOf(m)}
      amount={m.amount}
      order={index + first}
    />
  ));
}

export const voucherMovements = (data: MonthData): Movement[] =>
  data.movements
    .filter((m) => m.payment_method === VOUCHER)
    .sort((a, b) => (b.charged_on ?? "").localeCompare(a.charged_on ?? ""));

/** Credit, what was left from before and what was used. */
export function VoucherSum({ data, month }: { data: MonthData; month: string }) {
  const { credit, carried, spent } = data.vale!;
  const parts = [
    [`Crédito de ${nameOfMonth(month)}`, credit],
    [`Sobra de ${nameOfMonth(addMonths(month, -1))}`, carried],
    ["Já usamos", spent],
  ] as const;
  return (
    <div className="voucher-sum" style={{ "--i": 1 } as CSSProperties}>
      {parts.map(([name, amount]) => (
        <span key={name}>
          {name}
          <b>
            <MoneyText value={amount} />
          </b>
        </span>
      ))}
    </div>
  );
}

/** What came into and went out of the voucher. */
export function VoucherRows({ data, limit = Infinity }: { data: MonthData; limit?: number }) {
  const { credit, credit_day, credit_received } = data.vale!;
  const spent = voucherMovements(data).slice(0, limit);
  return (
    <>
      {spent.map((m, index) => (
        <EntryRow
          key={m.entry_id}
          icon={<CategoryIcon category={m.person ? "Pessoa" : m.category} />}
          name={m.description}
          detail={`${m.category}${day(m)}`}
          amount={m.amount}
          sign="out"
          order={index + 2}
        />
      ))}
      {spent.length < limit && Number(credit) > 0 && (
        <EntryRow
          icon={<CategoryIcon category="Vale" />}
          name="Crédito do vale"
          detail={`${credit_received ? "Entra sozinho todo mês" : "Ainda vai cair"}, dia ${credit_day}`}
          amount={credit}
          sign="in"
          order={spent.length + 2}
        />
      )}
    </>
  );
}

interface Props {
  card: CardView;
  data: MonthData;
  month: string;
  /** How many rows, before the link that shows them all. */
  limit: number;
  path: string;
  onLeave?: () => void;
}

/** Some of the purchases of a card, and the way to the rest. */
export function CardPurchases({ card, data, month, limit, path, onLeave }: Props) {
  const entries = (card.invoice?.entries ?? []).toSorted((a, b) => compareMoney(b.amount, a.amount));
  const text = card.voucher
    ? "Abrir o vale"
    : entries.length > limit
      ? `Ver as ${entries.length} compras da fatura`
      : "Abrir a fatura";
  return (
    <div className="card-purchases">
      {card.voucher ? (
        <>
          <VoucherSum data={data} month={month} />
          <VoucherRows data={data} limit={limit} />
        </>
      ) : entries.length ? (
        <PurchaseRows entries={entries.slice(0, limit)} />
      ) : (
        <p className="support">Nenhuma compra nesta fatura.</p>
      )}
      <Link
        className="outline-button see-invoice"
        style={{ "--i": limit + 2 } as CSSProperties}
        to={path}
        onClick={onLeave}
      >
        {text}
      </Link>
    </div>
  );
}
