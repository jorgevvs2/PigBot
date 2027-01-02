import { useState } from "react";
import { useGet, type Card, type Entry } from "../api";
import { dayAndMonth, monthAndYear } from "../format";
import { CategoryIcon } from "../ui/CategoryIcon";
import { EntryRow } from "../ui/EntryRow";
import { SidePanel } from "../ui/SidePanel";

const AT_ONCE = 50;

/** Everything that was ever bought with an inactive card. */
export function OldPurchasesPanel({ card, onClose }: { card: Card; onClose: () => void }) {
  const [limit, setLimit] = useState(AT_ONCE);
  const query = useGet<Entry[]>(`cards/${encodeURIComponent(card.payment_method)}/entries`);
  const entries = query.data ?? [];
  const dateOf = (entry: Entry) =>
    entry.occurred_on
      ? `${dayAndMonth(entry.occurred_on)} de ${entry.occurred_on.slice(0, 4)}`
      : `fatura de ${monthAndYear(entry.start_month)}`;
  return (
    <SidePanel title={`Compras no ${card.name}`} onClose={onClose}>
      {query.error ? (
        <p role="alert">Não conseguimos buscar as compras. Feche e tente de novo.</p>
      ) : !query.data ? (
        <p className="support">Buscando…</p>
      ) : !entries.length ? (
        <p className="support">Nenhuma compra neste cartão.</p>
      ) : (
        <div className="old-purchases">
          {entries.slice(0, limit).map((entry) => (
            <EntryRow
              key={entry.id}
              icon={<CategoryIcon category={entry.person ? "Pessoa" : entry.category} />}
              name={entry.description}
              detail={`${entry.person ? `De ${entry.person}` : entry.category}, ${dateOf(entry)}`}
              state={entry.total_months && entry.total_months > 1 ? `${entry.total_months} vezes` : ""}
              amount={entry.amount}
            />
          ))}
          {entries.length > limit && (
            <button
              type="button"
              className="outline-button"
              onClick={() => setLimit(limit + AT_ONCE)}
            >
              Ver mais compras
            </button>
          )}
        </div>
      )}
    </SidePanel>
  );
}
