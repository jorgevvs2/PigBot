import { Fragment, useState, type FormEvent } from "react";
import { useChange, useGet, type CardDates } from "../api";
import { Dialog } from "./Dialog";
import { newId } from "./EntryDialog";
import { LoadError } from "./LoadError";
import { showToast } from "./Toast";

/** The cards the bot knows. They are offered here even before they exist. */
const KNOWN = [
  { name: "Itaú", color: "orange" },
  { name: "Mercado Pago", color: "yellow" },
  { name: "Nubank", color: "purple" },
];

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
  const [rows, setRows] = useState(() => {
    const missing = KNOWN.filter(({ name }) => !cards.some((c) => c.payment_method === name)).map(
      (known) => ({
        ...known,
        payment_method: known.name,
        bank: known.name,
        closing_day: null,
        due_day: null,
        newId: newId(),
      }),
    );
    return [...cards.map((card) => ({ ...card, newId: null })), ...missing].map((card) => ({
      ...card,
      closing: String(card.closing_day ?? ""),
      due: String(card.due_day ?? ""),
      saved: card.closing_day !== null,
    }));
  });
  const [error, setError] = useState("");

  function edit(method: string, value: { closing?: string; due?: string }) {
    setRows(rows.map((row) => (row.payment_method === method ? { ...row, ...value } : row)));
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
        const body = {
          name: row.name,
          bank: row.bank,
          color: row.color,
          closing_day: Number(row.closing),
          due_day: Number(row.due),
        };
        if (row.newId) {
          await change.mutateAsync({ method: "POST", path: "cards", body: { ...body, id: row.newId } });
        }
        // Also after creating it: on a second try, the card may exist with the days of the first.
        await change.mutateAsync({
          method: "PUT",
          path: `cards/${encodeURIComponent(row.payment_method)}`,
          body,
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
          <Fragment key={row.payment_method}>
            <label>
              {row.name}: fecha no dia
              <input
                type="number"
                min={1}
                max={31}
                value={row.closing}
                onChange={(e) => edit(row.payment_method, { closing: e.target.value })}
              />
            </label>
            <label>
              {row.name}: vence no dia
              <input
                type="number"
                min={1}
                max={31}
                value={row.due}
                onChange={(e) => edit(row.payment_method, { due: e.target.value })}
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
