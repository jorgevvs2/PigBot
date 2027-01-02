import type { CSSProperties } from "react";
import type { MonthData } from "../../api";
import { PurchaseRows, VoucherRows, VoucherSum } from "../../cards/CardPurchases";
import type { CardView } from "../../cards/view";
import { formatReais, monthAndYear, nameOfMonth } from "../../format";
import { compareMoney } from "../../money-input";
import { dayOf } from "../../panels/due-text";
import { capital } from "../../ui/MonthBar";
import { MoneyText } from "../../ui/MoneyText";

const TEETH = 40;
const EDGE = Array.from({ length: TEETH }, (_, i) => {
  const right = 600 - i * 15;
  return `L${right - 7.5} 10L${right - 15} 0`;
}).join("");

interface Props {
  card: CardView;
  data: MonthData;
  month: string;
}

/** The invoice, or the statement of the voucher, on paper. Paper is light in the dark mode too. */
export function Invoice({ card, data, month }: Props) {
  const { invoice } = card;
  const entries = (invoice?.entries ?? []).toSorted((a, b) => compareMoney(b.amount, a.amount));
  const count = card.voucher ? 8 : Math.min(entries.length, 12);
  return (
    <article className={`paper card-${card.color}`}>
      <header>
        <div>
          <h2>{card.voucher ? "Extrato do vale" : `Fatura de ${nameOfMonth(month)}`}</h2>
          <span className="support">
            {card.voucher ? "A sobra passa para o mês seguinte" : invoice && whoseText(invoice)}
          </span>
        </div>
        <div>
          <b>{card.name}</b>
          <span className="support">
            {card.voucher
              ? capital(monthAndYear(month))
              : invoice?.due_on &&
                `${invoice.due_on < data.today ? "Venceu" : "Vence"} ${dayOf(invoice.due_on, data.today)}`}
          </span>
        </div>
      </header>
      {card.voucher ? (
        <>
          <VoucherSum data={data} month={month} />
          <VoucherRows data={data} />
        </>
      ) : entries.length ? (
        <PurchaseRows entries={entries} first={2} />
      ) : (
        <p className="support no-purchases">Nenhuma compra nesta fatura.</p>
      )}
      <footer style={{ "--i": count + 3 } as CSSProperties}>
        <span>{card.voucher ? "Saldo do vale" : "Total da fatura"}</span>
        <strong>
          <MoneyText value={card.amount} />
        </strong>
      </footer>
      <svg
        className="paper-teeth"
        viewBox="0 0 600 10"
        preserveAspectRatio="none"
        aria-hidden="true"
      >
        <path d={`M0 0H600${EDGE}Z`} />
      </svg>
    </article>
  );
}

function whoseText({ ours, others }: { ours: string; others: string }): string {
  if (Number(others) === 0) return Number(ours) === 0 ? "" : "Tudo nosso";
  return `${formatReais(ours)} nossos e ${formatReais(others)} de outras pessoas`;
}
