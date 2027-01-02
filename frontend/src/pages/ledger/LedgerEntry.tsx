import { useState } from "react";
import { Link } from "react-router";
import { isExpense, isIncome, useChange, type Card, type Movement } from "../../api";
import { showToast } from "../../components/Toast";
import { useOpenPanel } from "../../panels/PanelHost";
import { CategoryIcon } from "../../ui/CategoryIcon";
import { EntryRow } from "../../ui/EntryRow";
import { iconOfBill } from "../../ui/categories";
import { pathOfCard } from "../home/HomePage";
import { onCard, VOUCHER } from "./filters";
import { detailOf, isCredit, reasonOf, stateOf } from "./texts";

interface Props {
  item: Movement;
  cards: Card[];
  month: string;
  today: string;
  /** In the list, what left the money has a minus. Beside the calendar, only the income has a sign. */
  signed: boolean;
  order?: number;
}

function iconOf(m: Movement) {
  if (isCredit(m)) return <CategoryIcon category="Vale" />;
  if (isIncome(m.kind)) return <CategoryIcon category="Dinheiro" />;
  if (!isExpense(m.kind)) return <CategoryIcon category="Meta" />;
  if (m.person) return <CategoryIcon category="Pessoa" />;
  const icon = m.category === "Casa" ? iconOfBill(m.description) : undefined;
  return <CategoryIcon category={m.category} icon={icon} />;
}

/** A row that opens to tell why it counted, and to edit or delete it. */
export function LedgerEntry({ item, cards, month, today, signed, order }: Props) {
  const [open, setOpen] = useState(false);
  const income = isIncome(item.kind);
  const leaves = isExpense(item.kind) && !item.person;
  return (
    <>
      <EntryRow
        icon={iconOf(item)}
        name={item.description}
        detail={detailOf(item, cards)}
        state={stateOf(item, today)}
        amount={item.amount}
        sign={income ? "in" : signed && leaves ? "out" : undefined}
        order={order}
        open={open}
        onToggle={() => setOpen(!open)}
      />
      <div className={open ? "fold open" : "fold"}>
        <div>
          <div className="entry-detail">
            {reasonOf(item, cards, today)}
            {isCredit(item) ? (
              <Link className="text-button" to={pathOfCard(month, VOUCHER)}>
                Abrir o vale
              </Link>
            ) : (
              <Actions item={item} month={month} />
            )}
          </div>
        </div>
      </div>
    </>
  );
}

function Actions({ item, month }: { item: Movement; month: string }) {
  const openPanel = useOpenPanel();
  const change = useChange();
  const [asking, setAsking] = useState(false);
  const repeats = ["fixed", "fixed_income", "installment"].includes(item.kind);

  function remove() {
    change.mutate(
      { method: "DELETE", path: `entries/${item.entry_id}` },
      {
        onSuccess: () => showToast("Lançamento excluído."),
        onError: () => showToast("Não deu para excluir. Tente de novo.", "error"),
      },
    );
  }

  if (asking) {
    return (
      <>
        <p role="status">
          {repeats
            ? "Ele sai de todos os meses, inclusive os que já passaram."
            : onCard(item)
              ? "Ele sai da fatura e das contas do mês."
              : "Ele sai das contas do mês."}
        </p>
        <span>
          <button
            type="button"
            className="text-button late"
            disabled={change.isPending}
            onClick={remove}
          >
            Excluir de vez
          </button>
          <button type="button" className="text-button" autoFocus onClick={() => setAsking(false)}>
            Não excluir
          </button>
        </span>
      </>
    );
  }
  return (
    <span>
      <button
        type="button"
        className="text-button"
        onClick={() => openPanel({ panel: "entry", entryId: item.entry_id, month })}
      >
        Editar
      </button>
      <button type="button" className="text-button" onClick={() => setAsking(true)}>
        Excluir
      </button>
    </span>
  );
}
