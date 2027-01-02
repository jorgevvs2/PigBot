import { useRef, useState } from "react";
import { useGet, type MonthData, type VoucherConfig } from "../api";
import { compareMoney } from "../money-input";
import { nameOfMonth } from "../format";
import { TextInput } from "../ui/Field";
import { MoneyInput } from "../ui/MoneyInput";
import { focusFirstError, SidePanel } from "../ui/SidePanel";
import { isDay } from "./card-form";
import { useSave } from "./use-save";

interface Props {
  month: string;
  data: MonthData;
  onClose: () => void;
}

export function VoucherPanel(props: Props) {
  // The form copies this data once, so it must never start from an outdated copy.
  const config = useGet<VoucherConfig | null>("voucher", { cached: false });
  if (config.data !== undefined && !config.error) return <Form {...props} config={config.data} />;
  return (
    <SidePanel title="Vale Alelo" onClose={props.onClose}>
      {config.error ? (
        <p role="alert">Não conseguimos buscar os dados. Feche e tente de novo.</p>
      ) : (
        <p className="support">Buscando…</p>
      )}
    </SidePanel>
  );
}

function Form({ month, data, config, onClose }: Props & { config: VoucherConfig | null }) {
  const { panel, save, failure, saving } = useSave();
  const [monthly, setMonthly] = useState(config?.monthly_credit ?? "0.00");
  const [day, setDay] = useState(String(config?.credit_day ?? 1));
  const [start, setStart] = useState(config?.start_month ?? month);
  const [opening, setOpening] = useState(config?.opening_balance ?? "0.00");
  const hadOwn = Boolean(config && data.vale && data.vale.credit !== config.monthly_credit);
  // Without a credit of its own, the month follows the one of every month.
  const [own, setOwn] = useState(hadOwn ? data.vale!.credit : null);
  const [checked, setChecked] = useState(false);
  const body = useRef<HTMLDivElement>(null);

  const found = {
    monthly: compareMoney(monthly, "0.00") <= 0 ? "Escreva quanto cai por mês." : undefined,
    day: isDay(day) ? undefined : "Escreva um dia de 1 a 31.",
    start: /^20\d\d-(0[1-9]|1[0-2])$/.test(start) ? undefined : "Escolha o mês.",
  };
  const errors: Partial<typeof found> = checked ? found : {};
  const inUse = month >= start;

  function submit() {
    setChecked(true);
    if (found.monthly || found.day || found.start) return focusFirstError(body.current);
    const settings = {
      method: "PUT" as const,
      path: "voucher",
      body: {
        start_month: start,
        opening_balance: opening,
        monthly_credit: monthly,
        credit_day: Number(day),
      },
    };
    const credit = {
      method: "PUT" as const,
      path: `voucher/${month}`,
      body: { amount: own ?? monthly, received: data.vale?.credit_received ?? false },
    };
    const ofMonth = inUse && (hadOwn || own !== null);
    save(ofMonth ? [settings, credit] : settings, "Vale salvo.");
  }

  return (
    <SidePanel
      ref={panel}
      title={config ? "Editar vale" : "Adicionar vale Alelo"}
      onClose={onClose}
      onSubmit={submit}
      failure={failure}
    >
      <div ref={body} className="panel-fields">
        <MoneyInput
          big
          label="Quanto cai por mês?"
          value={monthly}
          onChange={setMonthly}
          error={errors.monthly}
        />
        <TextInput
          label="Cai todo dia"
          type="number"
          min={1}
          max={31}
          value={day}
          onChange={setDay}
          error={errors.day}
        />
        {inUse && (
          <MoneyInput
            label={`Crédito só de ${nameOfMonth(month)}`}
            value={own ?? monthly}
            onChange={setOwn}
          />
        )}
        <div>
          <div className="pair">
            <TextInput
              label="Começou em"
              type="month"
              value={start}
              onChange={setStart}
              error={errors.start}
            />
            <MoneyInput label="Saldo no começo" value={opening} onChange={setOpening} />
          </div>
          <p className="support hint">
            O vale fica separado do dinheiro que temos, e a sobra passa para o mês seguinte.
          </p>
        </div>
      </div>
      <button className="action-button save" disabled={saving}>
        {failure ? "Tentar de novo" : config ? "Salvar mudanças" : "Adicionar vale"}
      </button>
    </SidePanel>
  );
}
