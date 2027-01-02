import { Link } from "react-router";
import { useGet, type YearMonth } from "../../api";
import { Burst } from "../../components/Art";
import { Banks } from "../../components/Banks";
import { Cat, moodName } from "../../components/Cat";
import { Donut, YearChart } from "../../components/Charts";
import { EntryList } from "../../components/EntryList";
import { Icon, type IconName } from "../../components/Icon";
import { LoadError } from "../../components/LoadError";
import { Empty, Meter, Panel, Stat } from "../../components/Panel";
import { formatMoney } from "../../format";
import { pathOf } from "../../routes";
import type { TabProps } from "../FinancePage";

const SHOWN_PENDING = 5;

export function OverviewTab({ data, month }: TabProps) {
  const { summary, occurrences, categories, payments, voucher, saved } = data;
  const year = useGet<YearMonth[]>(`years/${month.slice(0, 4)}`);
  const balance = Number(summary.forecast_balance);
  const savings = summary.savings_rate === null ? null : Number(summary.savings_rate) * 100;
  const pending = occurrences.filter(
    (o) => !o.settled && o.kind !== "opening_balance" && o.kind !== "yield",
  );
  const ledger = (query: Record<string, string>) =>
    pathOf(month, "movimentacoes", new URLSearchParams(query));

  return (
    <>
      <div className="overview">
        <section className="balance">
          <Burst className="balance-burst" />
          <h2>
            <Icon name="wallet" />
            Saldo do mês
          </h2>
          <p className="balance-label">Saldo previsto</p>
          <p className="headline">{formatMoney(summary.forecast_balance)}</p>
          <dl className="status">
            <div>
              <dt>Saldo realizado</dt>
              <dd>{formatMoney(summary.actual_balance)}</dd>
            </div>
            <div>
              <dt>Falta receber</dt>
              <dd>{formatMoney(summary.to_receive)}</dd>
            </div>
            <div>
              <dt>Falta pagar</dt>
              <dd>{formatMoney(summary.to_pay)}</dd>
            </div>
          </dl>
        </section>
        <Stat
          label="Entradas previstas"
          value={formatMoney(summary.income)}
          detail={`${formatMoney(summary.income_received)} recebidos`}
          tone="lime"
          icon="in"
        />
        <Stat
          label="Despesas previstas"
          value={formatMoney(summary.expenses)}
          detail={`${formatMoney(summary.expenses_paid)} pagos`}
          tone="pink"
          icon="out"
        />
      </div>

      <div className="thirds">
        <Quick to={pathOf(month, "metas")} icon="goal" label="Dinheiro guardado" value={saved} />
        <Quick
          to={ledger({ aba: "receitas" })}
          icon="card"
          label="Vale Alelo disponível"
          value={voucher?.available ?? "0"}
        />
        <Quick
          to={pathOf(month, "cartoes")}
          icon="repeat"
          label="Reembolsos a receber"
          value={summary.third_party_pending}
        />
      </div>

      <div className="halves">
        <Panel title="Para onde vai o dinheiro">
          <Donut categories={categories} total={summary.expenses} />
          <dl className="breakdown">
            <div>
              <dt>Fixos</dt>
              <dd>{formatMoney(summary.fixed)}</dd>
            </div>
            <div>
              <dt>Parcelados</dt>
              <dd>{formatMoney(summary.installments)}</dd>
            </div>
            <div>
              <dt>Gastos únicos</dt>
              <dd>{formatMoney(summary.single)}</dd>
            </div>
          </dl>
        </Panel>
        <Panel title="O mês" action={<SeeMore to={ledger({})}>Calendário</SeeMore>}>
          <div className="mood">
            <Cat balance={balance} />
            <p>
              <strong>{moodName(balance)}</strong>
              Humor do saldo previsto
            </p>
          </div>
          <p className="savings">
            <span>Economia realizada</span>
            <strong>
              {savings === null
                ? "Sem receita recebida"
                : `${savings.toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%`}
            </strong>
          </p>
          <Meter percent={savings ?? 0} />
          <h3 className="subtitle">Pendências do mês</h3>
          {pending.length === 0 ? (
            <Empty>Sem pendências neste mês.</Empty>
          ) : (
            <>
              <EntryList occurrences={pending.slice(0, SHOWN_PENDING)} month={month} />
              {pending.length > SHOWN_PENDING && (
                <SeeMore to={ledger({ situacao: "Pendente" })}>
                  Ver as {pending.length} pendências
                </SeeMore>
              )}
            </>
          )}
        </Panel>
      </div>

      <Panel title="Cartões" action={<SeeMore to={pathOf(month, "cartoes")}>Ver todos</SeeMore>}>
        <Banks payments={payments} month={month} />
      </Panel>
      <Panel
        title="Previsão de saldo e entradas"
        action={<SeeMore to={pathOf(month, "ano")}>Resumo anual</SeeMore>}
      >
        {year.error && <LoadError query={year} />}
        {year.data && <YearChart months={year.data} month={month} show="balance" />}
      </Panel>
    </>
  );
}

function SeeMore({ to, children }: { to: string; children: React.ReactNode }) {
  return (
    <Link className="text-link" to={to}>
      {children}
    </Link>
  );
}

interface QuickProps {
  to: string;
  icon: IconName;
  label: string;
  value: string;
}

function Quick({ to, icon, label, value }: QuickProps) {
  return (
    <Link className="quick" to={to}>
      <Icon name={icon} />
      <span>
        {label}
        <strong>{formatMoney(value)}</strong>
      </span>
      <Icon name="right" />
    </Link>
  );
}
