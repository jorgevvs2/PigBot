import { useState, type FormEvent } from "react";
import { useChange } from "../api";
import { parseMoney, toMoneyInput } from "../format";
import { Dialog } from "./Dialog";
import { showToast } from "./Toast";

interface Props {
  title: string;
  label: string;
  value: string | null;
  path: string;
  /** Builds the request from the amount. Null means the field was left empty. */
  body: (amount: string | null) => unknown;
  allowEmpty?: boolean;
  onClose: () => void;
}

export function AmountDialog({ title, label, value, path, body, allowEmpty, onClose }: Props) {
  const change = useChange();
  const [text, setText] = useState(value ? toMoneyInput(value) : "");
  const [error, setError] = useState("");

  function save(event: FormEvent) {
    event.preventDefault();
    const amount = parseMoney(text);
    if (amount === null && !(allowEmpty && text.trim() === "")) {
      setError("Digite um valor como 1.234,56.");
      return;
    }
    change.mutate(
      { method: "PUT", path, body: body(amount) },
      {
        onSuccess: () => {
          showToast("Valor salvo");
          onClose();
        },
        onError: (e) => setError(e.message),
      },
    );
  }

  return (
    <Dialog title={title} onClose={onClose}>
      <form onSubmit={save}>
        <label>
          {label}
          <input
            inputMode="decimal"
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="0,00"
            autoFocus
          />
        </label>
        {allowEmpty && <p className="hint">Deixe vazio para remover.</p>}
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
    </Dialog>
  );
}
