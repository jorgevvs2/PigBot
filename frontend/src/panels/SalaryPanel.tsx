import { useRef, useState } from "react";
import { currentMonth } from "../format";
import { compareMoney } from "../money-input";
import { newId } from "../new-id";
import { TextInput } from "../ui/Field";
import { MoneyInput } from "../ui/MoneyInput";
import { focusFirstError, SidePanel } from "../ui/SidePanel";
import { useSave } from "./use-save";

/** A salary comes alone, every month from now on. */
export function SalaryPanel({ month, onClose }: { month: string; onClose: () => void }) {
  const { panel, save, failure, saving } = useSave();
  const [id] = useState(newId);
  const [amount, setAmount] = useState("0.00");
  const [name, setName] = useState("");
  const [day, setDay] = useState("5");
  const [checked, setChecked] = useState(false);
  const body = useRef<HTMLDivElement>(null);

  const badDay = !/^\d{1,2}$/.test(day) || Number(day) < 1 || Number(day) > 31;
  const errors = {
    amount: compareMoney(amount, "0.00") <= 0 ? "Escreva quanto é." : undefined,
    name: name.trim() ? undefined : "Escreva de quem é, como “Salário da Ana”.",
    day: badDay ? "Escreva um dia de 1 a 31." : undefined,
  };
  const shown: Partial<typeof errors> = checked ? errors : {};

  function submit() {
    setChecked(true);
    if (errors.amount || errors.name || errors.day) return focusFirstError(body.current);
    const entry = {
      id,
      kind: "fixed_income",
      description: name.trim(),
      category: "Salário",
      payment_method: null,
      amount,
      start_month: month > currentMonth() ? currentMonth() : month,
      day: Number(day),
    };
    save({ method: "POST", path: "entries", body: entry }, "Salário salvo.");
  }

  return (
    <SidePanel
      ref={panel}
      title="Adicionar salário"
      onClose={onClose}
      onSubmit={submit}
      failure={failure}
    >
      <div ref={body} className="panel-fields">
        <MoneyInput
          big
          label="Quanto é?"
          value={amount}
          onChange={setAmount}
          error={shown.amount}
        />
        <TextInput
          label="De quem é?"
          placeholder="Ex.: Salário da Ana"
          value={name}
          onChange={setName}
          error={shown.name}
          maxLength={200}
        />
        <div>
          <TextInput
            label="Cai todo dia"
            type="number"
            min={1}
            max={31}
            value={day}
            onChange={setDay}
            error={shown.day}
          />
          <p className="support hint">
            Ele entra sozinho todo mês, na data dele. Não precisa confirmar.
          </p>
        </div>
      </div>
      <button className="action-button save" disabled={saving}>
        {failure ? "Tentar de novo" : "Salvar salário"}
      </button>
    </SidePanel>
  );
}
