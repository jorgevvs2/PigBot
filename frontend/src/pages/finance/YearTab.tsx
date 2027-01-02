import { useState } from "react";
import { Link } from "react-router";
import { useGet, type CategoryTotal, type YearMonth } from "../../api";
import { AmountDialog } from "../../components/AmountDialog";
import { YearChart } from "../../components/Charts";
import { LoadError } from "../../components/LoadError";
import { Loading } from "../../components/Loading";
import { Meter, Panel, Stat } from "../../components/Panel";
import { formatMoney, monthAndYear, nameOfMonth, sumMoney } from "../../format";
import { pathOf } from "../../routes";
import type { TabProps } from "../FinancePage";

const COLUMNS = [
  ["Entradas", "income"],
  ["Fixos", "fixed"],
  ["À vista", "single"],
  ["Parcelas", "installments"],
  ["Metas", "contributions"],
  ["Saldo previsto", "forecast_balance"],
  ["Saldo realizado", "actual_balance"],
] as const;

export function YearTab({ data, month }: TabProps) {
  const year = month.slice(0, 4);
  const query = useGet<YearMonth[]>(`years/${year}`);
  if (query.error) return <LoadError query={query} />;
  if (!query.data) return <Loading />;
  const months = query.data;
  const total = (key: "expenses" | (typeof COLUMNS)[number][1]) =>
    sumMoney(months.map((m) => m[key]));

  return (
    <>
      <div className="thirds">
        <Stat
          label={`Entradas de ${year}`}
          value={formatMoney(total("income"))}
          detail="Previsão do ano"
          tone="lime"
          icon="in"
        />
        <Stat
          label={`Despesas de ${year}`}
          value={formatMoney(total("expenses"))}
          detail="Previsão da família"
          tone="pink"
          icon="out"
        />
        <Stat
          label={`Saldo previsto de ${year}`}
          value={formatMoney(total("forecast_balance"))}
          detail={`Realizado: ${formatMoney(total("actual_balance"))}`}
          tone="soft"
          icon="year"
        />
      </div>
      <Panel title="Entradas e saldo previsto">
        <YearChart months={months} month={month} show="balance" />
      </Panel>
      <Panel title="Evolução das parcelas">
        <YearChart months={months} month={month} show="installments" />
      </Panel>
      <Panel title="Mês a mês">
        <div className="table-scroll" tabIndex={0} role="region" aria-label={`Resumo de ${year}`}>
          <table>
            <thead>
              <tr>
                <th scope="col">Mês</th>
                {COLUMNS.map(([label]) => (
                  <th key={label} scope="col">
                    {label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {months.map((m) => (
                <tr key={m.month}>
                  <th scope="row">
                    <Link to={pathOf(m.month, "")}>{nameOfMonth(m.month)}</Link>
                  </th>
                  {COLUMNS.map(([label, key]) => (
                    <Money key={label} value={m[key]} />
                  ))}
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr>
                <th scope="row">Total</th>
                {COLUMNS.map(([label, key]) => (
                  <Money key={label} value={total(key)} />
                ))}
              </tr>
            </tfoot>
          </table>
        </div>
      </Panel>
      <Limits categories={data.categories} month={month} />
    </>
  );
}

function Money({ value }: { value: string }) {
  const number = Number(value);
  return (
    <td className={number === 0 ? "zero" : number < 0 ? "negative" : undefined}>
      {formatMoney(value)}
    </td>
  );
}

function Limits({ categories, month }: { categories: CategoryTotal[]; month: string }) {
  const [showAll, setShowAll] = useState(false);
  const [editing, setEditing] = useState<CategoryTotal | null>(null);
  const visible = categories.filter((c) => showAll || Number(c.spent) > 0 || c.limit !== null);
  const largest = Math.max(...categories.map((c) => Number(c.spent)), 1);

  return (
    <Panel
      title={`Limites em ${monthAndYear(month)}`}
      action={
        <button className="link" onClick={() => setShowAll(!showAll)}>
          {showAll ? "Só as usadas" : "Todas as categorias"}
        </button>
      }
    >
      <ul className="categories">
        {visible.map((c) => {
          const spent = Number(c.spent);
          const over = c.limit !== null && spent > Number(c.limit);
          return (
            <li key={c.category}>
              <button onClick={() => setEditing(c)} title="Definir limite">
                <span>{c.category}</span>
                <span>
                  {formatMoney(c.spent)}
                  {c.limit && <small> de {formatMoney(c.limit)}</small>}
                </span>
                <Meter percent={(spent / (Number(c.limit) || largest)) * 100} over={over} />
                {over && <small className="over-text">Passou do limite</small>}
              </button>
            </li>
          );
        })}
      </ul>
      <p className="hint">Toque em uma categoria para definir o limite mensal.</p>
      {editing && (
        <AmountDialog
          title={`Limite de ${editing.category}`}
          label="Limite por mês"
          value={editing.limit}
          path={`limits/${encodeURIComponent(editing.category)}`}
          body={(amount) => ({ amount })}
          allowEmpty
          onClose={() => setEditing(null)}
        />
      )}
    </Panel>
  );
}
