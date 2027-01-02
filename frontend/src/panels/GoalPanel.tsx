import { useRef, useState } from "react";
import type { Goal } from "../api";
import { formatMoney } from "../format";
import { addMoney, compareMoney, negate } from "../money-input";
import { TextInput } from "../ui/Field";
import { MoneyInput } from "../ui/MoneyInput";
import { MoneyText } from "../ui/MoneyText";
import { focusFirstError, SidePanel } from "../ui/SidePanel";
import { DeleteButton } from "./DeleteButton";
import { forecastText } from "./goal-forecast";
import { useSave } from "./use-save";

interface Props {
  /** Without it, the panel creates a new one. */
  goal?: Goal;
  month: string;
  onClose: () => void;
}

export function GoalPanel({ goal, month, onClose }: Props) {
  const { panel, save, failure, saving } = useSave();
  const [target, setTarget] = useState(goal?.target ?? "0.00");
  const [name, setName] = useState(goal?.name ?? "");
  const [monthly, setMonthly] = useState(goal?.monthly ?? "0.00");
  const [checked, setChecked] = useState(false);
  const body = useRef<HTMLDivElement>(null);

  const noTarget = compareMoney(target, "0.00") <= 0;
  const hadNoTarget = goal !== undefined && goal.target === null;
  const errors = {
    target: noTarget && !hadNoTarget ? "Escreva quanto querem juntar." : undefined,
    name: name.trim() ? undefined : "Escreva para que é a meta.",
  };
  const shown: Partial<typeof errors> = checked ? errors : {};

  const saved = goal?.saved ?? "0.00";
  const difference = addMoney(target, negate(saved));
  const remaining = compareMoney(difference, "0.00") > 0 ? difference : "0.00";
  const forecast = noTarget ? "" : forecastText(remaining, monthly, month);
  const path = goal && `goals/${encodeURIComponent(goal.category)}`;
  const before = goal && compareMoney(goal.initial, "0.00") > 0 ? goal.initial : null;

  function submit() {
    setChecked(true);
    if (errors.target || errors.name) return focusFirstError(body.current);
    const fields = {
      name: name.trim(),
      target: noTarget ? null : target,
      initial: goal?.initial ?? "0.00",
      monthly: compareMoney(monthly, "0.00") > 0 ? monthly : null,
    };
    if (path) save({ method: "PUT", path, body: fields }, "Mudanças salvas.");
    else save({ method: "POST", path: "goals", body: fields }, "Meta criada.");
  }

  return (
    <SidePanel
      ref={panel}
      title={goal ? "Editar meta" : "Criar meta"}
      onClose={onClose}
      onSubmit={submit}
      failure={failure}
    >
      <div ref={body} className="panel-fields">
        <MoneyInput
          big
          label="Quanto queremos juntar?"
          value={target}
          onChange={setTarget}
          error={shown.target}
        />
        <TextInput
          label="Para quê?"
          placeholder="Ex.: viagem, geladeira"
          value={name}
          onChange={setName}
          error={shown.name}
          maxLength={80}
        />
        <MoneyInput
          label="Quanto dá para guardar por mês?"
          value={monthly}
          onChange={setMonthly}
        />
        <div className="after after-two" role="status">
          <div>
            <span>Já guardamos</span>
            <strong>
              <MoneyText value={saved} />
            </strong>
          </div>
          <div>
            <span>Faltam</span>
            <strong>
              <MoneyText value={remaining} />
            </strong>
          </div>
        </div>
        {forecast && <p className="support hint">{forecast}</p>}
      </div>
      <div className="panel-foot">
        <button className="action-button save" disabled={saving}>
          {failure ? "Tentar de novo" : goal ? "Salvar meta" : "Criar meta"}
        </button>
        {path && (
          <>
            <DeleteButton
              label="Excluir meta"
              warning={
                before
                  ? `Os ${formatMoney(before)} que já estavam na meta quando ela foi criada saem do total.`
                  : "A meta sai da lista. Não dá para desfazer."
              }
              confirm="Excluir de vez"
              disabled={saving}
              onConfirm={() => save({ method: "DELETE", path }, "Meta excluída.")}
            />
            <p className="support hint">
              O dinheiro guardado não some. Ele passa para “Sem meta”.
            </p>
          </>
        )}
      </div>
    </SidePanel>
  );
}
