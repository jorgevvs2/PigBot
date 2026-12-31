import { useState } from "react";
import { isSaving, useChange, useGet, type Entry, type Goal, type Goals } from "../../api";
import { AddEntry } from "../../components/AddEntry";
import { Burst, Flower, Spark } from "../../components/Art";
import { EntryDialog } from "../../components/EntryDialog";
import { GoalDialog } from "../../components/GoalDialog";
import { Icon } from "../../components/Icon";
import { LoadError } from "../../components/LoadError";
import { Loading } from "../../components/Loading";
import { Empty, Meter, Panel, Stat } from "../../components/Panel";
import { formatMoney, monthAndYear } from "../../format";
import type { TabProps } from "../FinancePage";

const TONES = [
  { className: "pink", Art: Flower },
  { className: "lime", Art: Burst },
  { className: "soft", Art: Spark },
];

export function GoalsTab({ month }: TabProps) {
  const query = useGet<Goals>(`goals?month=${month}`);
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState<Goal | null>(null);

  if (query.error) return <LoadError query={query} />;
  if (!query.data) return <Loading />;
  const { goals, total, without_goal, completed } = query.data;

  return (
    <>
      <div className="thirds">
        <Stat
          label="Total guardado"
          value={formatMoney(total)}
          detail={`Até ${monthAndYear(month)}`}
          tone="soft"
          icon="wallet"
        />
        <Stat
          label="Sem meta"
          value={formatMoney(without_goal)}
          detail="Reserva separada"
          tone="lime"
          icon="wallet"
        />
        <Stat
          label="Metas concluídas"
          value={`${completed} de ${goals.length}`}
          detail="Com o valor já guardado"
          tone="pink"
          icon="goal"
        />
      </div>
      <Panel
        title="Metas"
        action={
          <button className="primary" onClick={() => setCreating(true)}>
            <Icon name="plus" />
            Meta
          </button>
        }
      >
        {goals.length === 0 && <Empty>Crie uma meta para acompanhar os aportes.</Empty>}
        <ul className="goals">
          {goals.map((goal, index) => {
            const { className, Art } = TONES[index % TONES.length]!;
            const target = Number(goal.target);
            const percent = target ? Math.floor((Number(goal.saved) / target) * 100) : 0;
            return (
              <li key={goal.category} className={`goal ${className}`}>
                <div className="goal-head">
                  <Art />
                  <h3>{goal.name}</h3>
                  <button aria-label={`Editar meta ${goal.name}`} onClick={() => setEditing(goal)}>
                    <Icon name="edit" />
                  </button>
                </div>
                <small>Guardado</small>
                <p className="figure">{formatMoney(goal.saved)}</p>
                <Meter percent={percent} />
                <p className="goal-values">
                  <span>{goal.target ? `${percent}% da meta` : "Sem valor definido"}</span>
                  {goal.target && <strong>{formatMoney(goal.target)}</strong>}
                </p>
                <AddEntry
                  month={month}
                  label="Aporte"
                  defaults={{
                    kind: "contribution",
                    category: goal.category,
                    description: `Aporte: ${goal.name}`,
                  }}
                />
              </li>
            );
          })}
        </ul>
      </Panel>
      <Savings month={month} goals={goals} />
      {creating && <GoalDialog onClose={() => setCreating(false)} />}
      {editing && <GoalDialog goal={editing} onClose={() => setEditing(null)} />}
    </>
  );
}

function Savings({ month, goals }: { month: string; goals: Goal[] }) {
  const query = useGet<Entry[]>("entries");
  const change = useChange();
  const [editing, setEditing] = useState<string | null>(null);
  const savings = query.data?.filter((e) => isSaving(e.kind) && e.start_month <= month);

  return (
    <Panel
      title="Reservas e aportes"
      action={
        <AddEntry
          month={month}
          label="Saldo inicial"
          defaults={{ kind: "opening_balance", category: "Guardado sem meta" }}
        />
      }
    >
      {query.error && <LoadError query={query} />}
      {change.error && (
        <p className="error" role="alert">
          {change.error.message}
        </p>
      )}
      {savings?.length === 0 && <Empty>Registre o que já estava guardado e os aportes.</Empty>}
      <ul className="rows">
        {savings?.map((e) => (
          <li key={e.id}>
            <input
              type="checkbox"
              checked={e.settled_count > 0}
              aria-label={`${e.description}: guardado`}
              disabled={change.isPending}
              onChange={(event) =>
                change.mutate({
                  method: "PUT",
                  path: `entries/${e.id}/settlements/${e.start_month}`,
                  body: { settled: event.target.checked },
                })
              }
            />
            <button className="entry" onClick={() => setEditing(e.id)}>
              <span className="what">{e.description}</span>
              <span className="where">
                {goals.find((g) => g.category === e.category)?.name ?? e.category}
              </span>
            </button>
            <span className="when">{monthAndYear(e.start_month)}</span>
            <span className="amount">
              {formatMoney(e.amount)}
              <small>{e.kind === "contribution" ? "Aporte" : "Saldo inicial"}</small>
            </span>
          </li>
        ))}
      </ul>
      <p className="hint">
        Saldo inicial é dinheiro que já existia. Aporte sai do orçamento do mês para a reserva.
      </p>
      {editing && <EntryDialog month={month} entryId={editing} onClose={() => setEditing(null)} />}
    </Panel>
  );
}
