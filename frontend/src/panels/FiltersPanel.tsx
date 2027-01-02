import { useRef, useState } from "react";
import type { Card, Movement } from "../api";
import {
  countOf,
  itemsOf,
  KINDS,
  NO_FILTERS,
  PLAIN_METHODS,
  STATES,
  toggled,
  VOUCHER,
  type Filters,
} from "../pages/ledger/filters";
import { plural } from "../text";
import { CategoryIcon } from "../ui/CategoryIcon";
import { Chips } from "../ui/Chips";
import { MiniCard } from "../cards/MiniCard";
import { EXPENSE_CATEGORIES, MAIN_CATEGORIES } from "../ui/categories";
import { SidePanel, type PanelHandle } from "../ui/SidePanel";

interface Props {
  filters: Filters;
  movements: Movement[];
  cards: Card[];
  onApply: (filters: Filters) => void;
  onClose: () => void;
}

export function FiltersPanel({ filters, movements, cards, onApply, onClose }: Props) {
  const panel = useRef<PanelHandle>(null);
  const [draft, setDraft] = useState(filters);
  const count = itemsOf(movements, "tudo", draft, "").length;
  const press = (group: keyof Filters) => (value: string) =>
    setDraft(toggled(draft, group, value));

  const used = (method: string) => movements.some((m) => m.payment_method === method);
  const methods = [
    ...cards
      .filter((card) => !card.inactive_since || used(card.payment_method))
      .map((card) => ({
        value: card.payment_method,
        label: card.name,
        art: <MiniCard color={card.color} />,
      })),
    { value: VOUCHER, label: "Alelo", art: <MiniCard color="green" /> },
    // The less common ones only take room when the month has them.
    ...PLAIN_METHODS.filter(
      (method, index) => index < 2 || used(method) || draft.methods.includes(method),
    ).map((value) => ({ value, label: value })),
  ];
  const categories = EXPENSE_CATEGORIES.filter(
    (category) =>
      MAIN_CATEGORIES.includes(category) ||
      draft.categories.includes(category) ||
      movements.some((m) => m.category === category && !m.person),
  ).map((value) => ({ value, label: value, art: <CategoryIcon category={value} /> }));

  return (
    <SidePanel
      ref={panel}
      title="Filtros"
      onClose={onClose}
      onSubmit={() => panel.current?.close(() => onApply(draft))}
    >
      <div className="panel-fields filter-groups">
        <Chips
          label="Tipo"
          showLabel
          options={[...KINDS]}
          value={draft.kinds}
          onChange={press("kinds")}
        />
        <Chips
          label="Como pagou"
          showLabel
          options={methods}
          value={draft.methods}
          onChange={press("methods")}
        />
        <Chips
          label="Categoria"
          showLabel
          options={categories}
          value={draft.categories}
          onChange={press("categories")}
        />
        <Chips
          label="Situação"
          showLabel
          options={[...STATES]}
          value={draft.states}
          onChange={press("states")}
        />
      </div>
      <div className="panel-foot">
        <button className="action-button save" disabled={count === 0}>
          {count
            ? `Mostrar ${plural(count, "lançamento", "lançamentos")}`
            : "Nenhum lançamento assim"}
        </button>
        {countOf(draft) > 0 && (
          <button type="button" className="text-button" onClick={() => setDraft(NO_FILTERS)}>
            Limpar filtros
          </button>
        )}
      </div>
    </SidePanel>
  );
}
