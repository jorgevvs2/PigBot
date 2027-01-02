import { useRef, useState } from "react";
import type { Card, Goals, MonthData } from "../api";
import { formatReais } from "../format";
import { addMoney, negate } from "../money-input";
import { newId } from "../new-id";
import { unlockSound } from "../pigbot/coin-sound";
import { Chips } from "../ui/Chips";
import { Icon } from "../ui/Icon";
import { MoneyInput } from "../ui/MoneyInput";
import { MoneyText } from "../ui/MoneyText";
import { SelectMenu } from "../ui/SelectMenu";
import { focusFirstError, SidePanel } from "../ui/SidePanel";
import { refusalToSave } from "./goal-forecast";
import { useSave } from "./use-save";

const ACCUMULATED = "Dinheiro acumulado";
const WITHOUT_GOAL = "Guardado sem meta";
const CASH = "Dinheiro";

export const nameOfAccount = (account: string | null) =>
  account === CASH ? "Dinheiro em casa" : (account ?? "Não informado");

interface Props {
  goals: Goals;
  /** The goal on screen, already chosen in the form. */
  category: string | null;
  now: MonthData;
  cards: Card[];
  onClose: () => void;
  /** After the panel is gone. Receives the goal that got the money. */
  onSaved: (category: string | null) => void;
}

export function SavePanel({ goals, category, now, cards, onClose, onSaved }: Props) {
  const { panel, save, failure, saving } = useSave();
  const [id] = useState(newId);
  const inUse = cards.filter((card) => !card.inactive_since);
  const origins = [...inUse.map((card) => `Conta do ${card.name}`), ACCUMULATED];
  const accounts = [
    ...inUse.map((card) => ({ value: card.payment_method, label: card.name })),
    { value: CASH, label: nameOfAccount(CASH) },
  ];
  // Most people save from and into the same places as the last time.
  const last = goals.history.find((one) => one.saved_from !== ACCUMULATED);
  const [origin, setOrigin] = useState(
    () => origins.find((one) => one === last?.saved_from) ?? origins[0]!,
  );
  const [account, setAccount] = useState(
    () => (accounts.find(({ value }) => value === last?.account) ?? accounts[0]!).value,
  );
  const [chosen, setChosen] = useState(category ?? WITHOUT_GOAL);
  const goal = goals.goals.find((one) => one.category === chosen);
  const [amount, setAmount] = useState(goal?.monthly ?? "0.00");
  const [checked, setChecked] = useState(false);
  const body = useRef<HTMLDivElement>(null);

  const accumulated = origin === ACCUMULATED;
  const refusal = refusalToSave(
    amount,
    goal?.remaining ?? null,
    accumulated ? null : now.money.balance,
  );
  const after = addMoney(goal?.saved ?? goals.without_goal, amount);
  const percent = goal?.target
    ? Math.min(100, Math.floor((Number(after) / Number(goal.target)) * 100))
    : null;

  function submit() {
    setChecked(true);
    if (refusal) return focusFirstError(body.current);
    unlockSound();
    const entry = {
      id,
      kind: accumulated ? "opening_balance" : "contribution",
      description: goal ? `Guardado para ${goal.name}` : WITHOUT_GOAL,
      category: chosen,
      payment_method: account,
      amount,
      start_month: now.today.slice(0, 7),
      day: Number(now.today.slice(8)),
      settled: true,
      ...(!accumulated && { saved_from: origin }),
    };
    save({ method: "POST", path: "entries", body: entry }, "Dinheiro guardado.", () =>
      onSaved(goal?.category ?? null),
    );
  }

  return (
    <SidePanel
      ref={panel}
      title="Guardar dinheiro"
      onClose={onClose}
      onSubmit={submit}
      failure={failure}
    >
      <div ref={body} className="panel-fields">
        <MoneyInput
          big
          label="Quanto vamos guardar?"
          value={amount}
          onChange={setAmount}
          error={checked ? refusal : undefined}
        />
        <SelectMenu
          label="Para qual meta?"
          value={chosen}
          options={[
            ...goals.goals.map((one) => ({ value: one.category, label: one.name })),
            { value: WITHOUT_GOAL, label: "Sem meta" },
          ].map((one) => ({ ...one, art: <GoalIcon /> }))}
          onChange={setChosen}
        />
        <div>
          <Chips
            label="De onde saiu?"
            showLabel
            options={origins.map((value) => ({ value, label: value }))}
            value={origin}
            onChange={setOrigin}
          />
          <p className="support hint">
            {accumulated
              ? "Já estava guardado antes, então não sai do dinheiro que temos."
              : "Sai do dinheiro que temos neste mês."}
          </p>
        </div>
        <Chips
          label="Em qual conta ele está agora?"
          showLabel
          options={accounts}
          value={account}
          onChange={setAccount}
        />
        <div className="after after-two" role="status">
          <div>
            <span>
              {goal?.name ?? "Sem meta"}
              {percent !== null && `, ${percent}% de ${formatReais(goal!.target!)}`}
            </span>
            <strong>
              <MoneyText value={after} run={450} />
            </strong>
          </div>
          <div>
            <span>Dinheiro que temos</span>
            <strong>
              <MoneyText
                value={
                  accumulated ? now.money.balance : addMoney(now.money.balance, negate(amount))
                }
                run={450}
              />
            </strong>
          </div>
        </div>
      </div>
      <button className="action-button save" disabled={saving}>
        {failure ? "Tentar de novo" : "Guardar"}
      </button>
    </SidePanel>
  );
}

function GoalIcon() {
  return (
    <span className="category-icon goal-icon">
      <Icon name="cofre" />
    </span>
  );
}
