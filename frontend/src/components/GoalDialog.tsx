import { useState, type FormEvent } from "react";
import { useChange, type Goal } from "../api";
import { parseMoney, toMoneyInput } from "../format";
import { Dialog } from "./Dialog";
import { showToast } from "./Toast";

export function GoalDialog({ goal, onClose }: { goal?: Goal; onClose: () => void }) {
  const change = useChange();
  const [name, setName] = useState(goal?.name ?? "");
  const [target, setTarget] = useState(goal?.target ? toMoneyInput(goal.target) : "");
  const [initial, setInitial] = useState(
    goal && Number(goal.initial) > 0 ? toMoneyInput(goal.initial) : "",
  );
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const [error, setError] = useState("");
  const path = goal ? `goals/${encodeURIComponent(goal.category)}` : "goals";

  const handlers = (message: string) => ({
    onSuccess: () => {
      showToast(message);
      onClose();
    },
    onError: (e: Error) => setError(e.message),
  });

  function save(event: FormEvent) {
    event.preventDefault();
    const amounts = [target, initial].map((text) => (text.trim() ? parseMoney(text) : "0"));
    if (amounts.includes(null)) {
      setError("Digite os valores como 1.234,56.");
      return;
    }
    const body = { name, target: Number(amounts[0]) ? amounts[0] : null, initial: amounts[1] };
    change.mutate({ method: goal ? "PUT" : "POST", path, body }, handlers("Meta salva"));
  }

  return (
    <Dialog title={goal ? "Editar meta" : "Nova meta"} onClose={onClose}>
      <form onSubmit={save}>
        <div className="fields">
          <label className="wide">
            Nome da meta
            <input
              required
              autoFocus
              maxLength={80}
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </label>
          <label>
            Valor da meta
            <input
              inputMode="decimal"
              placeholder="0,00"
              value={target}
              onChange={(e) => setTarget(e.target.value)}
            />
          </label>
          <label>
            Já guardado antes
            <input
              inputMode="decimal"
              placeholder="0,00"
              value={initial}
              onChange={(e) => setInitial(e.target.value)}
            />
          </label>
        </div>
        {confirmingDelete && (
          <p className="hint">
            Os aportes desta meta continuam guardados, mas ficam sem meta.
            {Number(goal?.initial) > 0 && " O valor já guardado antes sai do total."}
          </p>
        )}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <div className="actions">
          <button className="primary" disabled={change.isPending}>
            Salvar meta
          </button>
          {goal &&
            (confirmingDelete ? (
              <button
                type="button"
                className="danger"
                disabled={change.isPending}
                onClick={() => change.mutate({ method: "DELETE", path }, handlers("Meta excluída"))}
              >
                Excluir a meta
              </button>
            ) : (
              <button type="button" className="link" onClick={() => setConfirmingDelete(true)}>
                Excluir
              </button>
            ))}
        </div>
      </form>
    </Dialog>
  );
}
