import { useState } from "react";
import { Link } from "react-router";
import { AddEntry } from "../../components/AddEntry";
import { Banks, ledgerOf } from "../../components/Banks";
import { CardsDialog } from "../../components/CardsDialog";
import { Icon } from "../../components/Icon";
import { Empty, Panel } from "../../components/Panel";
import { formatMoney } from "../../format";
import type { TabProps } from "../FinancePage";

export function CardsTab({ data, month }: TabProps) {
  const [editing, setEditing] = useState(false);
  return (
    <>
      <Panel
        title="Cartões"
        action={
          <AddEntry
            className="primary"
            month={month}
            label="Compra"
            defaults={{ payment_method: "Itaú" }}
          />
        }
      >
        <Banks payments={data.payments} month={month} />
        <p className="hint">
          Ao lançar uma compra aqui, use a data de vencimento da fatura. Pelo bot, use a data da
          compra: ele calcula a fatura. Não lance o pagamento da fatura inteira de novo.
        </p>
        <div className="actions">
          <button onClick={() => setEditing(true)}>Fechamento e vencimento</button>
        </div>
        {editing && <CardsDialog onClose={() => setEditing(false)} />}
      </Panel>
      <Panel title="Totais por forma de pagamento">
        {data.payments.length === 0 && <Empty>Sem compras neste mês.</Empty>}
        <ul className="accounts">
          {data.payments.map((p) => (
            <li key={p.payment_method}>
              <Link to={ledgerOf(month, p.payment_method)}>
                <Icon name="card" />
                <span>
                  <strong>{p.payment_method}</strong>
                  <small>
                    {p.count === 1 ? "1 compra" : `${p.count} compras`} · Família{" "}
                    {formatMoney(p.spent)}
                  </small>
                </span>
                <strong>{formatMoney(p.total)}</strong>
                <Icon name="right" />
              </Link>
            </li>
          ))}
        </ul>
      </Panel>
    </>
  );
}
