import { useState } from "react";
import { isInvestment, useGet, type YearMonth } from "../../api";
import { AddEntry } from "../../components/AddEntry";
import { AmountDialog } from "../../components/AmountDialog";
import { EntryList } from "../../components/EntryList";
import { LoadError } from "../../components/LoadError";
import { Empty, Panel, Stat } from "../../components/Panel";
import { formatMoney, nameOfMonth } from "../../format";
import type { TabProps } from "../FinancePage";

export function InvestmentsTab({ data, month }: TabProps) {
  const year = useGet<YearMonth[]>(`years/${month.slice(0, 4)}`);
  const [editing, setEditing] = useState(false);
  const movements = data.occurrences.filter((o) => isInvestment(o.kind));

  return (
    <>
      <div className="thirds">
        <Stat
          label="Saldo investido"
          value={formatMoney(data.invested)}
          detail="Só o que já foi confirmado"
          tone="soft"
          icon="year"
        />
        <Stat
          label="Aplicações do mês"
          value={formatMoney(data.summary.investments)}
          detail="Previstas e realizadas"
          tone="lime"
          icon="out"
        />
        <Stat
          label="Resgates do mês"
          value={formatMoney(data.summary.redemptions)}
          detail="Previstos e realizados"
          tone="pink"
          icon="in"
        />
      </div>
      <Panel
        title="Movimentações"
        action={
          <AddEntry
            className="primary"
            month={month}
            label="Movimentação"
            defaults={{ kind: "investment", category: "Investimentos" }}
          />
        }
      >
        {movements.length === 0 && <Empty>Nenhum investimento movimentado neste mês.</Empty>}
        <EntryList occurrences={movements} month={month} />
        <button className="link" onClick={() => setEditing(true)}>
          Saldo inicial investido: {formatMoney(data.initial_investment)}
        </button>
      </Panel>
      <Panel title={`Saldo investido em ${month.slice(0, 4)}`}>
        {year.error && <LoadError query={year} />}
        <dl className="month-grid">
          {year.data?.map((m) => (
            <div key={m.month}>
              <dt>{nameOfMonth(m.month)}</dt>
              <dd>{formatMoney(m.invested)}</dd>
            </div>
          ))}
        </dl>
        <p className="hint">
          O saldo soma o que vocês registram, sem cotação automática nem previsão de rendimento.
        </p>
      </Panel>
      {editing && (
        <AmountDialog
          title="Saldo inicial investido"
          label="Valor já investido antes do primeiro lançamento"
          value={data.initial_investment}
          path="investments"
          body={(amount) => ({ initial_balance: amount })}
          onClose={() => setEditing(false)}
        />
      )}
    </>
  );
}
