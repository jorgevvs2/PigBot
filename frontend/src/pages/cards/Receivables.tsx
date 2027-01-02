import { useChange, type Card, type Receivable } from "../../api";
import { nameOfCard } from "../../cards/view";
import { showToast } from "../../components/Toast";
import { sumMoney } from "../../format";
import { dayOf } from "../../panels/due-text";
import { CheckBox } from "../../ui/CheckBox";
import { MoneyText } from "../../ui/MoneyText";

interface Props {
  items: Receivable[];
  cards: Card[];
  today: string;
}

/** What other people bought with our cards, and still have to give back. */
export function Receivables({ items, cards, today }: Props) {
  const change = useChange();
  const missing = sumMoney(items.filter((one) => !one.received).map((one) => one.amount));

  function detailOf(one: Receivable): string {
    if (!one.received) return `${one.description}, no ${nameOfCard(cards, one.payment_method)}`;
    return one.received_on ? `Pagou no ${dayOf(one.received_on, today)}` : "Já pagou";
  }
  const toggle = (one: Receivable) =>
    change.mutate(
      {
        method: "PUT",
        path: `entries/${one.entry_id}/reimbursements/${one.settle_month}`,
        body: { settled: !one.received },
      },
      { onError: () => showToast("Não deu para salvar. Tente de novo.", "error") },
    );

  return (
    <div className="board arrive i1">
      <header>
        <div>
          <h3>Para receber</h3>
          <span className="support">
            {items.length ? "Marque quem já pagou" : "Ninguém tem nada para devolver"}
          </span>
        </div>
        {items.length > 0 && (
          <div>
            <span className="support">Falta</span>
            <strong>
              <MoneyText value={missing} run={600} />
            </strong>
          </div>
        )}
      </header>
      {items.map((one) => (
        <label key={`${one.entry_id}/${one.settle_month}`}>
          <input
            type="checkbox"
            checked={one.received}
            disabled={change.isPending}
            onChange={() => toggle(one)}
          />
          <CheckBox />
          <span>
            <b className="crossable">{one.person}</b>
            <br />
            <small className="support">{detailOf(one)}</small>
          </span>
          <span className="crossable">
            <MoneyText value={one.amount} />
          </span>
        </label>
      ))}
    </div>
  );
}
