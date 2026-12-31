import { useState, type FormEvent } from "react";
import { useChange, useGet, type Voucher, type VoucherConfig } from "../api";
import { monthAndYear, parseMoney, toMoneyInput } from "../format";
import { Dialog } from "./Dialog";
import { LoadError } from "./LoadError";
import { showToast } from "./Toast";

interface Props {
  month: string;
  voucher: Voucher | null;
  onClose: () => void;
}

export function VoucherDialog(props: Props) {
  // The form copies this data once, so it must never start from an outdated copy.
  const config = useGet<VoucherConfig | null>("voucher", { cached: false });
  return (
    <Dialog title="Configurar Vale Alelo" onClose={props.onClose}>
      {config.error && <LoadError query={config} />}
      {config.data !== undefined && <VoucherForm {...props} config={config.data} />}
    </Dialog>
  );
}

function VoucherForm({ month, voucher, config, onClose }: Props & { config: VoucherConfig | null }) {
  const change = useChange();
  const [start, setStart] = useState(config?.start_month ?? month);
  const [opening, setOpening] = useState(toMoneyInput(config?.opening_balance ?? "0"));
  const [monthly, setMonthly] = useState(config ? toMoneyInput(config.monthly_credit) : "");
  const [day, setDay] = useState(String(config?.credit_day ?? 23));
  const own = voucher && config && voucher.credit !== config.monthly_credit;
  const [credit, setCredit] = useState(own ? toMoneyInput(voucher.credit) : "");
  const [error, setError] = useState("");

  async function save(event: FormEvent) {
    event.preventDefault();
    const [openingValue, monthlyValue] = [parseMoney(opening), parseMoney(monthly)];
    const creditValue = credit.trim() ? parseMoney(credit) : monthlyValue;
    if (openingValue === null || monthlyValue === null || creditValue === null) {
      setError("Digite os valores como 1.234,56.");
      return;
    }
    try {
      await change.mutateAsync({
        method: "PUT",
        path: "voucher",
        body: {
          start_month: start,
          opening_balance: openingValue,
          monthly_credit: monthlyValue,
          credit_day: Number(day),
        },
      });
      if (month >= start && (credit.trim() || own)) {
        await change.mutateAsync({
          method: "PUT",
          path: `voucher/${month}`,
          body: { amount: creditValue, received: voucher?.credit_received ?? false },
        });
      }
      showToast("Alelo atualizado");
      onClose();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <form onSubmit={save}>
      <div className="fields">
        <label>
          Mês de início
          <input type="month" required value={start} onChange={(e) => setStart(e.target.value)} />
        </label>
        <label>
          Saldo inicial
          <input
            required
            inputMode="decimal"
            value={opening}
            onChange={(e) => setOpening(e.target.value)}
          />
        </label>
        <label>
          Crédito mensal
          <input
            required
            inputMode="decimal"
            placeholder="0,00"
            value={monthly}
            onChange={(e) => setMonthly(e.target.value)}
          />
        </label>
        <label>
          Dia do crédito
          <input
            type="number"
            required
            min={1}
            max={31}
            value={day}
            onChange={(e) => setDay(e.target.value)}
          />
        </label>
        <label className="wide">
          Crédito diferente em {monthAndYear(month)} (opcional)
          <input
            inputMode="decimal"
            placeholder="Usar o valor mensal"
            value={credit}
            onChange={(e) => setCredit(e.target.value)}
          />
        </label>
      </div>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div className="actions">
        <button className="primary" disabled={change.isPending}>
          Salvar
        </button>
      </div>
    </form>
  );
}
