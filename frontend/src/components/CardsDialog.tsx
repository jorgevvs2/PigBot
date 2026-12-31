import { Fragment, useState, type FormEvent } from "react";
import { useChange, useGet, type CardDates } from "../api";
import { Dialog } from "./Dialog";
import { LoadError } from "./LoadError";
import { showToast } from "./Toast";

interface Props {
  onClose: () => void;
}

export function CardsDialog({ onClose }: Props) {
  // The form copies this data once, so it must never start from an outdated copy.
  const cards = useGet<CardDates[]>("cards", { cached: false });
  return (
    <Dialog title="Fechamento e vencimento" onClose={onClose}>
      {cards.error && <LoadError query={cards} />}
      {cards.data && <CardsForm cards={cards.data} onClose={onClose} />}
    </Dialog>
  );
}

function CardsForm({ cards, onClose }: Props & { cards: CardDates[] }) {
  const change = useChange();
  const [rows, setRows] = useState(
    cards.map((card) => ({
      name: card.payment_method,
      closing: String(card.closing_day ?? ""),
      due: String(card.due_day ?? ""),
      saved: card.closing_day !== null,
    })),
  );
  const [error, setError] = useState("");

  function edit(name: string, value: { closing?: string; due?: string }) {
    setRows(rows.map((row) => (row.name === name ? { ...row, ...value } : row)));
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    const filled = rows.filter((row) => row.closing || row.due);
    const incomplete = rows.find(
      (row) => (row.saved || row.closing || row.due) && !(row.closing && row.due),
    );
    if (incomplete) {
      setError(`Preencha os dois dias do ${incomplete.name}.`);
      return;
    }
    try {
      for (const row of filled) {
        await change.mutateAsync({
          method: "PUT",
          path: `cards/${encodeURIComponent(row.name)}`,
          body: { closing_day: Number(row.closing), due_day: Number(row.due) },
        });
      }
      showToast("Cartões atualizados");
      onClose();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <form onSubmit={save}>
      <p className="hint">
        O bot usa estes dias para saber em que mês a compra conta. Compra no dia do fechamento
        entra na fatura seguinte.
      </p>
      <div className="fields">
        {rows.map((row) => (
          <Fragment key={row.name}>
            <label>
              {row.name}: fecha no dia
              <input
                type="number"
                min={1}
                max={31}
                value={row.closing}
                onChange={(e) => edit(row.name, { closing: e.target.value })}
              />
            </label>
            <label>
              {row.name}: vence no dia
              <input
                type="number"
                min={1}
                max={31}
                value={row.due}
                onChange={(e) => edit(row.name, { due: e.target.value })}
              />
            </label>
          </Fragment>
        ))}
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
