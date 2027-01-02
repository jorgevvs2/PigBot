import { useState, type CSSProperties } from "react";
import type { Goals, Saving } from "../../api";
import { formatReais, nameOfMonth } from "../../format";
import { useOpenPanel } from "../../panels/PanelHost";
import { nameOfAccount } from "../../panels/SavePanel";

const FIRST = 3;
const MORE = 10;
const order = (i: number) => ({ "--i": i }) as CSSProperties;

function dateText(date: string, today: string): string {
  if (date === today) return "Hoje";
  const text = `${Number(date.slice(8))} de ${nameOfMonth(date.slice(0, 7))}`;
  return date.slice(0, 4) === today.slice(0, 4) ? text : `${text} de ${date.slice(0, 4)}`;
}

export function Origins({
  history,
  today,
  month,
}: {
  history: Saving[];
  today: string;
  month: string;
}) {
  const [open, setOpen] = useState(true);
  const [count, setCount] = useState(FIRST);
  const openPanel = useOpenPanel();
  return (
    <div>
      <header className="arrive">
        <h2>De onde veio o dinheiro</h2>
        <button
          type="button"
          className="text-button toggle-origins"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        >
          {open ? "Esconder" : "Mostrar"}
        </button>
      </header>
      <div className={open ? "fold open" : "fold"} inert={!open}>
        <div>
          {history.length === 0 && (
            <p className="support">Cada valor guardado aparece aqui, com a data e a conta.</p>
          )}
          {history.length > 0 && (
            <ul className="origin-list">
              <li className="origin-head arrive" aria-hidden="true">
                <span>Quando</span>
                <span>Meta</span>
                <span>De onde saiu</span>
                <span>Onde está</span>
                <span>Valor</span>
              </li>
              {history.slice(0, count).map((saving, i) => (
                <li key={saving.entry_id} className="arrive" style={order((i % MORE) + 1)}>
                  <span>{dateText(saving.date, today)}</span>
                  <span>
                    <button
                      type="button"
                      className="origin-goal"
                      aria-label={`Editar: ${saving.goal ?? "Sem meta"}, ${formatReais(saving.amount)}`}
                      onClick={() =>
                        openPanel({ panel: "entry", entryId: saving.entry_id, month })
                      }
                    >
                      {saving.goal ?? "Sem meta"}
                    </button>
                  </span>
                  <span>{saving.saved_from ?? "Não informado"}</span>
                  <span>{nameOfAccount(saving.account)}</span>
                  <span>{formatReais(saving.amount)}</span>
                </li>
              ))}
            </ul>
          )}
          {history.length > count && (
            <button
              type="button"
              className="text-button origins-more"
              onClick={() => setCount(count + MORE)}
            >
              Ver mais
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

export function Accounts({ accounts, total }: Pick<Goals, "accounts" | "total">) {
  if (!accounts.length) return null;
  return (
    <div>
      <h2 className="arrive">Onde ele está guardado</h2>
      <ul className="accounts">
        {accounts.map((account, i) => {
          const share = Number(total) > 0 ? (Number(account.total) / Number(total)) * 100 : 0;
          const style = { "--i": i + 1, "--p": Math.max(0, Math.min(100, share)) };
          return (
            <li key={account.account ?? ""} className="arrive" style={style as CSSProperties}>
              <b>{nameOfAccount(account.account)}</b>
              <strong>{formatReais(account.total)}</strong>
              <span className="meter">
                <i />
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
