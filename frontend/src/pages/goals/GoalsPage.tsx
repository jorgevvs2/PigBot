import { useEffect, useRef, useState, type CSSProperties, type Ref } from "react";
import type { Card, Goal, Goals, MonthData } from "../../api";
import { formatReais } from "../../format";
import { compareMoney } from "../../money-input";
import { motionAllowed } from "../../motion";
import { Scene, useArrived } from "../../motion/Scene";
import { GoalPanel } from "../../panels/GoalPanel";
import { SavePanel } from "../../panels/SavePanel";
import { PigbotWindow, type PigbotHandle } from "../../pigbot/PigbotWindow";
import { plural } from "../../text";
import { EmptyPage } from "../../ui/EmptyState";
import { MoneyText } from "../../ui/MoneyText";
import { Accounts, Origins } from "./Savings";

interface Props {
  goals: Goals;
  /** The month of today, from which the money leaves. */
  now: MonthData;
  cards: Card[];
}

const order = (i: number) => ({ "--i": i }) as CSSProperties;

export function GoalsPage({ goals, now, cards }: Props) {
  const pig = useRef<PigbotHandle>(null);
  const [chosen, setChosen] = useState<string | null>(null);
  const [panel, setPanel] = useState<"save" | "edit" | "create" | null>(null);
  // What was on screen before saving stays there until the coin lands.
  const [held, setHeld] = useState<Goals | null>(null);
  const shown = held ?? goals;

  const current =
    shown.goals.find((goal) => goal.category === chosen) ??
    shown.goals.find((goal) => goal.monthly) ??
    shown.goals[0];
  const others = shown.goals
    .filter((goal) => goal !== current)
    .sort((a, b) => compareMoney(b.saved, a.saved));

  function choose(category: string) {
    setChosen(category);
    if (matchMedia("(max-width: 819px)").matches) scrollTo({ top: 0, behavior: "smooth" });
  }

  function openSave() {
    setHeld(goals);
    setPanel("save");
  }
  function closePanel() {
    setPanel(null);
    setHeld(null);
  }
  /** Runs right after closePanel, once the server confirmed. */
  async function receive(category: string | null) {
    if (!motionAllowed() || !pig.current) return;
    setHeld(shown);
    if (category) setChosen(category);
    if (scrollY > 0) {
      scrollTo({ top: 0, behavior: "smooth" });
      await new Promise((resolve) => setTimeout(resolve, 600));
    }
    await pig.current?.dropCoin();
    setHeld(null);
  }

  const panels = (
    <>
      {panel === "save" && (
        <SavePanel
          goals={goals}
          category={current?.category ?? null}
          now={now}
          cards={cards}
          onClose={closePanel}
          onSaved={receive}
        />
      )}
      {(panel === "edit" || panel === "create") && (
        <GoalPanel
          goal={panel === "edit" ? current : undefined}
          month={now.money.month}
          onClose={closePanel}
        />
      )}
    </>
  );

  if (!current && Number(goals.total) === 0) {
    return (
      <div className="page">
        <EmptyPage
          gauge={0}
          title="O que vamos realizar primeiro?"
          text="Crie uma meta. Cada valor guardado enche o Pigbot mais um pouco."
        >
          <button type="button" className="solid-button" onClick={() => setPanel("create")}>
            Criar meta
          </button>
          <button type="button" className="text-button" onClick={openSave}>
            Guardar sem meta
          </button>
        </EmptyPage>
        {panels}
      </div>
    );
  }
  return (
    <div className="page goals-page">
      <Scene name="goals/top" className="band goals-top">
        <h1 className="visually-hidden">Metas</h1>
        <GoalPigbot ref={pig} percent={current?.percent ?? null} />
        <div className="goals-side">
          <div className="goals-total arrive i1">
            <span>Já guardamos</span>
            <strong>
              <MoneyText value={shown.total} run={1100} />
            </strong>
          </div>
          <div
            key={`current ${current?.category}`}
            className={`current-goal ${chosen ? "changed" : "arrive i2"}`}
          >
            <h2>{current?.name ?? "Sem meta"}</h2>
            <p className="goal-amount" style={order(1)}>
              <strong>
                <MoneyText value={current?.saved ?? shown.without_goal} run={700} />
              </strong>
              {current?.target && <span>de {formatReais(current.target)}</span>}
            </p>
            <p style={order(2)}>
              {current ? textOf(current) : "Dinheiro guardado que ainda não tem destino"}
            </p>
            <div className="buttons" style={order(3)}>
              <button type="button" className="solid-button" onClick={openSave}>
                Guardar dinheiro
              </button>
              <button
                type="button"
                className="outline-button"
                onClick={() => setPanel(current ? "edit" : "create")}
              >
                {current ? "Editar meta" : "Criar meta"}
              </button>
            </div>
          </div>
          <div
            key={`others ${current?.category}`}
            className={`other-goals ${chosen ? "changed" : "arrive i3"}`}
          >
            {others.map((goal, i) => (
              <button
                key={goal.category}
                type="button"
                className="other-goal"
                style={order(i + 1)}
                onClick={() => choose(goal.category)}
              >
                <span>
                  {goal.name}
                  <b>{formatReais(goal.saved)}</b>
                </span>
                {goal.percent !== null && (
                  <span
                    className="meter"
                    style={{ "--p": Math.min(100, goal.percent) } as CSSProperties}
                  >
                    <i />
                  </span>
                )}
                <small>
                  {goal.target
                    ? `${goal.percent}% de ${formatReais(goal.target)}`
                    : "Sem valor definido"}
                </small>
              </button>
            ))}
            {current && Number(shown.without_goal) !== 0 && (
              <div className="other-goal" style={order(others.length + 1)}>
                <span>
                  Sem meta<b>{formatReais(shown.without_goal)}</b>
                </span>
                <small>Dinheiro guardado que ainda não tem destino</small>
              </div>
            )}
            {current && (
              <button
                type="button"
                className="text-button"
                style={order(others.length + 2)}
                onClick={() => setPanel("create")}
              >
                + Criar outra meta
              </button>
            )}
          </div>
        </div>
      </Scene>
      <Scene name="goals/origins" className="section origins">
        <Origins history={shown.history} today={now.today} month={now.money.month} />
        <Accounts accounts={shown.accounts} total={shown.total} />
      </Scene>
      {panels}
    </div>
  );
}

function textOf(goal: Goal): string {
  if (goal.remaining === null) return "Esta meta ainda não tem um valor definido.";
  if (Number(goal.remaining) <= 0) return "Meta completa. Conseguimos!";
  const missing = `Faltam ${formatReais(goal.remaining)}.`;
  if (!goal.monthly || !goal.months_left) return missing;
  const verb = goal.months_left === 1 ? "falta" : "faltam";
  return `${missing} Guardando ${formatReais(goal.monthly)} por mês, ${verb} ${plural(goal.months_left, "mês", "meses")}.`;
}

/** The belly starts empty and fills when the page arrives. */
function GoalPigbot({
  ref,
  percent,
}: {
  ref: Ref<PigbotHandle>;
  percent: number | null;
}) {
  const arrived = useArrived();
  const [filled, setFilled] = useState(!motionAllowed());
  useEffect(() => {
    if (!arrived) return;
    const wait = setTimeout(() => setFilled(true), 450);
    return () => clearTimeout(wait);
  }, [arrived]);
  // Without a target there is no gauge to fill.
  if (percent === null) return <PigbotWindow key="plain" ref={ref} mood="calm" />;
  return <PigbotWindow key="gauge" ref={ref} gauge={filled ? Math.min(100, percent) : 0} />;
}
