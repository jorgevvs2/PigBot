import { useState } from "react";
import { useGet, type MonthData } from "../api";
import { formatReais, sumMoney } from "../format";
import { compareMoney, typeMoney } from "../money-input";
import { CategoryIcon } from "../ui/CategoryIcon";
import { MoneyText } from "../ui/MoneyText";
import { SidePanel } from "../ui/SidePanel";
import { useSave } from "./use-save";

interface Props {
  month: string;
  onClose: () => void;
}

/** One limit for each category. It is only a warning. */
export function LimitsPanel({ month, onClose }: Props) {
  const { panel, save, failure, saving } = useSave();
  const { data } = useGet<MonthData>(`months/${month}`);
  // Only what was changed: the rest stays as it is on the server.
  const [changed, setChanged] = useState<Record<string, string | null>>({});
  const [focused, setFocused] = useState<string | null>(null);

  const rows = (data?.spending ?? []).map((row) => ({
    ...row,
    limit: row.category in changed ? changed[row.category]! : row.limit,
  }));
  const set = (category: string, limit: string | null) =>
    setChanged((before) => ({ ...before, [category]: limit }));

  return (
    <SidePanel
      ref={panel}
      title="Definir limites"
      onClose={onClose}
      failure={failure}
      onSubmit={() =>
        save({ method: "PUT", path: "limits", body: { limits: changed } }, "Limites salvos.")
      }
    >
      <p className="support">
        O limite vale todo mês, até vocês mudarem. Ele é só um aviso e não impede nenhum gasto.
      </p>
      <div className="limit-list">
        {rows.map(({ category, spent, limit }) => (
          <div
            key={category}
            className={focused === category ? "limit-row chosen" : "limit-row"}
            onFocus={() => setFocused(category)}
          >
            <CategoryIcon category={category} />
            <div>
              <label htmlFor={`limit-${category}`}>{category}</label>
              <small>
                {compareMoney(spent, "0.00") > 0
                  ? `Já gastamos ${formatReais(spent)}`
                  : "Nenhum gasto neste mês"}
              </small>
              {focused === category && limit !== null && (
                <button
                  type="button"
                  className="text-button"
                  onClick={() => {
                    set(category, null);
                    document.getElementById(`limit-${category}`)?.focus();
                  }}
                >
                  Tirar limite
                </button>
              )}
            </div>
            <input
              id={`limit-${category}`}
              inputMode="numeric"
              autoComplete="off"
              placeholder="Sem limite"
              value={limit === null ? "" : formatReais(limit)}
              onChange={(event) => {
                // Whole reais: what is typed gets its cents here.
                const amount = typeMoney(`${event.target.value.replace(/\D/g, "")}00`);
                set(category, compareMoney(amount, "0.00") > 0 ? amount : null);
              }}
            />
          </div>
        ))}
      </div>
      <div className="after after-two limit-total">
        <span>Somando todos os limites</span>
        <strong>
          <MoneyText value={sumMoney(rows.flatMap(({ limit }) => limit ?? []))} />
        </strong>
      </div>
      <button className="action-button save" disabled={saving || !data}>
        {failure ? "Tentar de novo" : "Salvar limites"}
      </button>
    </SidePanel>
  );
}
