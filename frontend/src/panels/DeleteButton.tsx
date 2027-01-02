import { useState } from "react";

interface Props {
  label: string;
  /** What is lost, shown before the second press. */
  warning: string;
  confirm: string;
  disabled: boolean;
  onConfirm: () => void;
}

/** Asks before deleting, without another window. */
export function DeleteButton({ label, warning, confirm, disabled, onConfirm }: Props) {
  const [asking, setAsking] = useState(false);
  return (
    <div className="panel-delete">
      {asking && (
        <p className="support" role="status">
          {warning}
        </p>
      )}
      <button
        key={String(asking)}
        type="button"
        className={asking ? "text-button late" : "text-button"}
        disabled={disabled}
        onClick={() => (asking ? onConfirm() : setAsking(true))}
      >
        {asking ? confirm : label}
      </button>
      {asking && (
        <button type="button" className="text-button" autoFocus onClick={() => setAsking(false)}>
          Não excluir
        </button>
      )}
    </div>
  );
}
