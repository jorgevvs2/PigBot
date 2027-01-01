import { useState } from "react";
import { useSearchParams } from "react-router";
import {
  isExpense,
  isIncome,
  KIND_LABELS,
  latestFirst,
  useGet,
  type Entry,
  type Occurrence,
} from "../../api";
import { AddEntry } from "../../components/AddEntry";
import { EntryDialog } from "../../components/EntryDialog";
import { EntryList } from "../../components/EntryList";
import { LoadError } from "../../components/LoadError";
import { Empty, Meter, Panel } from "../../components/Panel";
import { formatMoney, monthAndYear, sumMoney, today } from "../../format";
import type { TabProps } from "../FinancePage";

const ALL = "Todos";
const EXPENSES = "Despesas";
const INCOMES = "Receitas";
const CONFIRMED = "Confirmado";
const PENDING = "Pendente";
const BY_DATE = "Lançamento";
const BY_DUE_DATE = "Vencimento";

export function LedgerTab(props: TabProps) {
  // Opening the section through a link starts with the filters of that link.
  const [params] = useSearchParams();
  return (
    <>
      <Ledger
        key={params.toString()}
        {...props}
        payment={params.get("pagamento") ?? ALL}
        state={params.get("situacao") ?? ALL}
      />
      <Scheduled month={props.month} />
    </>
  );
}

function matchesKind(o: Occurrence, filter: string): boolean {
  if (filter === ALL) return true;
  if (filter === EXPENSES) return isExpense(o.kind);
  if (filter === INCOMES) return isIncome(o.kind);
  return KIND_LABELS[o.kind] === filter;
}

function Ledger({ data, month, ...initial }: TabProps & { payment: string; state: string }) {
  const [search, setSearch] = useState("");
  const [kind, setKind] = useState(ALL);
  const [payment, setPayment] = useState(initial.payment);
  const [category, setCategory] = useState(ALL);
  const [state, setState] = useState(initial.state);
  const [order, setOrder] = useState(BY_DATE);

  // Money saved before the first month is shown with the goals.
  const all = data.occurrences.filter((o) => o.kind !== "opening_balance");
  const text = search.trim().toLowerCase();
  const visible = all.filter(
    (o) =>
      [o.description, o.person, o.category, o.payment_method]
        .join(" ")
        .toLowerCase()
        .includes(text) &&
      matchesKind(o, kind) &&
      (payment === ALL || o.payment_method === payment) &&
      (category === ALL || o.category === category) &&
      (state === ALL || o.settled === (state === CONFIRMED)),
  );
  const total = (test: (o: Occurrence) => boolean) =>
    formatMoney(sumMoney(visible.filter(test).map((o) => o.amount)));
  const kinds = [...new Set(all.map((o) => KIND_LABELS[o.kind]))].sort();

  return (
    <Panel
      title={`Lançamentos de ${monthAndYear(month)}`}
      action={<AddEntry className="primary" month={month} label="Lançamento" />}
    >
      <div className="ledger-filters">
        <input
          type="search"
          aria-label="Buscar lançamento"
          placeholder="Buscar lançamento"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <Filter
          label="Tipo"
          value={kind}
          options={[EXPENSES, INCOMES, ...kinds]}
          onChange={setKind}
        />
        <Filter
          label="Pagamento"
          value={payment}
          options={data.payments.map((p) => p.payment_method)}
          onChange={setPayment}
        />
        <Filter
          label="Categoria"
          value={category}
          options={[...new Set(all.map((o) => o.category))].sort((a, b) => a.localeCompare(b))}
          onChange={setCategory}
        />
        <Filter
          label="Situação"
          value={state}
          options={[CONFIRMED, PENDING]}
          onChange={setState}
        />
        <label>
          Ordenar por
          <select value={order} onChange={(e) => setOrder(e.target.value)}>
            <option>{BY_DATE}</option>
            <option>{BY_DUE_DATE}</option>
          </select>
        </label>
      </div>
      {visible.length === 0 ? (
        <Empty>
          {all.length === 0
            ? "Nada lançado neste mês. Comece por um novo lançamento."
            : "Nenhum lançamento com estes filtros."}
        </Empty>
      ) : (
        <>
          {order === BY_DATE && (
            <p className="hint">
              Os mais recentes primeiro. No fim, os que ainda vão acontecer e as compras no cartão
              sem a data do lançamento.
            </p>
          )}
          <EntryList
            // They already come in the order of their due dates.
            occurrences={order === BY_DATE ? latestFirst(visible, today()) : visible}
            month={month}
          />
          <p className="totals">
            <span>{visible.length === 1 ? "1 lançamento" : `${visible.length} lançamentos`}</span>
            <span>
              Receitas <strong>{total((o) => isIncome(o.kind))}</strong>
            </span>
            <span>
              Compras <strong>{total((o) => isExpense(o.kind))}</strong>
            </span>
          </p>
        </>
      )}
    </Panel>
  );
}

interface FilterProps {
  label: string;
  value: string;
  options: string[];
  onChange: (value: string) => void;
}

function Filter({ label, value, options, onChange }: FilterProps) {
  // The chosen value may not exist in the month that has just been opened.
  const choices = value === ALL || options.includes(value) ? options : [value, ...options];
  return (
    <label>
      {label}
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        {[ALL, ...choices].map((o) => (
          <option key={o}>{o}</option>
        ))}
      </select>
    </label>
  );
}

function Scheduled({ month }: { month: string }) {
  const query = useGet<Entry[]>("entries");
  const [editing, setEditing] = useState<string | null>(null);
  const entries = query.data?.filter(
    (e) =>
      ["installment", "fixed", "fixed_income"].includes(e.kind) &&
      (e.last_month === null || e.last_month >= month),
  );

  return (
    <Panel
      title="Fixos e parcelas"
      action={
        <AddEntry month={month} label="Parcelar compra" defaults={{ kind: "installment" }} />
      }
    >
      {query.error && <LoadError query={query} />}
      {entries?.length === 0 && <Empty>Nada programado deste mês em diante.</Empty>}
      <ul className="scheduled">
        {entries?.map((e) => {
          const done = e.paid_before + e.settled_count;
          const unit = e.kind === "installment" ? "parcelas" : "meses";
          return (
            <li key={e.id}>
              <button onClick={() => setEditing(e.id)}>
                <span className="what">
                  {e.description}
                  {e.person && <span className="tag person">{e.person}</span>}
                </span>
                <span className="amount">
                  {formatMoney(e.amount)}
                  <small>por mês</small>
                </span>
                <span className="where">
                  {KIND_LABELS[e.kind]}
                  {e.payment_method && ` · ${e.payment_method}`}
                </span>
                {e.total_months && <Meter percent={(done / e.total_months) * 100} />}
                <span className="where">
                  {e.total_months
                    ? `${done} de ${e.total_months} ${unit}, até ${monthAndYear(e.last_month!)}`
                    : `${done} ${done === 1 ? "mês confirmado" : "meses confirmados"}, sem data para acabar`}
                </span>
              </button>
            </li>
          );
        })}
      </ul>
      {editing && <EntryDialog month={month} entryId={editing} onClose={() => setEditing(null)} />}
    </Panel>
  );
}
