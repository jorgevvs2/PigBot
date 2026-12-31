import { useState } from "react";
import { isExpense, isIncome, useChange } from "../../api";
import { AddEntry } from "../../components/AddEntry";
import { EntryList } from "../../components/EntryList";
import { Icon } from "../../components/Icon";
import { Empty, Panel, Stat } from "../../components/Panel";
import { VoucherDialog } from "../../components/VoucherDialog";
import { formatMoney } from "../../format";
import type { TabProps } from "../FinancePage";

export function IncomeTab({ data, month }: TabProps) {
  const { summary, occurrences } = data;
  const incomes = occurrences.filter((o) => isIncome(o.kind));
  const purchases = occurrences.filter((o) => isExpense(o.kind) && o.payment_method === "Alelo");

  return (
    <>
      <div className="thirds">
        <Stat
          label="Receitas previstas"
          value={formatMoney(summary.income)}
          detail="Dinheiro"
          tone="lime"
          icon="wallet"
        />
        <Stat
          label="Já recebido"
          value={formatMoney(summary.income_received)}
          detail="Receitas confirmadas"
          tone="soft"
          icon="check"
        />
        <Stat
          label="Falta receber"
          value={formatMoney(summary.to_receive)}
          detail="Receitas pendentes"
          tone="pink"
          icon="clock"
        />
      </div>
      <Panel
        title="Receitas do mês"
        action={
          <AddEntry
            className="primary"
            month={month}
            label="Receita"
            defaults={{ kind: "fixed_income", category: "Salário" }}
          />
        }
      >
        {incomes.length === 0 && <Empty>Nenhuma receita neste mês.</Empty>}
        <EntryList occurrences={incomes} month={month} />
      </Panel>
      <VoucherPanel data={data} month={month} />
      <Panel
        title="Compras com Alelo"
        action={
          <AddEntry
            month={month}
            label="Compra"
            defaults={{ category: "Mercado", payment_method: "Alelo" }}
          />
        }
      >
        {purchases.length === 0 && <Empty>Nenhuma compra com Alelo neste mês.</Empty>}
        <EntryList occurrences={purchases} month={month} />
        <p className="hint">
          O saldo do Alelo passa de um mês para o outro e não entra no saldo em dinheiro.
        </p>
      </Panel>
    </>
  );
}

function VoucherPanel({ data: { voucher }, month }: TabProps) {
  const change = useChange();
  const [editing, setEditing] = useState(false);

  return (
    <section className="balance">
      <div className="balance-head">
        <h2>
          <Icon name="card" />
          Vale Alelo
        </h2>
        <button onClick={() => setEditing(true)}>Configurar</button>
      </div>
      {voucher ? (
        <>
          <p className="balance-label">Saldo disponível</p>
          <p className="headline">{formatMoney(voucher.available)}</p>
          <dl className="status">
            <div>
              <dt>Crédito do dia {voucher.credit_day}</dt>
              <dd>{formatMoney(voucher.credit)}</dd>
            </div>
            <div>
              <dt>Saldo previsto</dt>
              <dd>{formatMoney(voucher.forecast)}</dd>
            </div>
            <div>
              <dt>Compras confirmadas</dt>
              <dd>{formatMoney(voucher.paid)}</dd>
            </div>
          </dl>
          <label className="check">
            <input
              type="checkbox"
              checked={voucher.credit_received}
              disabled={change.isPending}
              onChange={(e) =>
                change.mutate({
                  method: "PUT",
                  path: `voucher/${month}`,
                  body: { amount: voucher.credit, received: e.target.checked },
                })
              }
            />
            Crédito do mês recebido
          </label>
        </>
      ) : (
        <p>Informe o crédito mensal e o mês de início para acompanhar o saldo.</p>
      )}
      {change.error && <p role="alert">{change.error.message}</p>}
      {editing && (
        <VoucherDialog month={month} voucher={voucher} onClose={() => setEditing(false)} />
      )}
    </section>
  );
}
