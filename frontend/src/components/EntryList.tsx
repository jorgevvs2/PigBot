import { useState } from "react";
import { isIncome, KIND_LABELS, useChange, type Occurrence } from "../api";
import { dayAndMonth, formatMoney } from "../format";
import { EntryDialog } from "./EntryDialog";

interface Props {
  occurrences: Occurrence[];
  month: string;
  /** Confirms the refund of someone else's purchase, instead of its payment. */
  refunds?: boolean;
}

export function EntryList({ occurrences, month, refunds = false }: Props) {
  const change = useChange();
  const [editing, setEditing] = useState<string | null>(null);

  return (
    <>
      {change.error && (
        <p className="error" role="alert">
          {change.error.message}
        </p>
      )}
      <ul className="rows">
        {occurrences.map((o) => {
          const done = refunds ? o.reimbursed : o.settled;
          const enters = isIncome(o.kind) || o.kind === "redemption";
          return (
            <li key={o.entry_id}>
              <input
                type="checkbox"
                checked={done}
                aria-label={
                  refunds
                    ? `Reembolso de ${o.description} recebido`
                    : `${o.description}: confirmado neste mês`
                }
                disabled={change.isPending}
                onChange={(e) =>
                  change.mutate({
                    method: "PUT",
                    path: `entries/${o.entry_id}/${refunds ? "reimbursements" : "settlements"}/${month}`,
                    body: { settled: e.target.checked },
                  })
                }
              />
              <button className="entry" onClick={() => setEditing(o.entry_id)}>
                <span className="what">
                  {o.description}
                  {o.person && !refunds && <span className="tag person">{o.person}</span>}
                </span>
                <span className="where">
                  {[
                    !refunds && o.category,
                    o.payment_method,
                    o.installment && `${o.installment}/${o.total_months}`,
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </span>
              </button>
              <span className="when">
                {o.occurred_on && dayAndMonth(o.occurred_on)}
                {o.occurred_on !== o.due_date && <small>vence {dayAndMonth(o.due_date)}</small>}
              </span>
              <span className={enters ? "amount in" : "amount"}>
                {enters && "+ "}
                {formatMoney(o.amount)}
                <small>{refunds ? (done ? "Recebido" : "Pendente") : KIND_LABELS[o.kind]}</small>
              </span>
            </li>
          );
        })}
      </ul>
      {editing && (
        <EntryDialog month={month} entryId={editing} onClose={() => setEditing(null)} />
      )}
    </>
  );
}
