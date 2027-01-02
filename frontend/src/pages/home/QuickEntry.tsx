import { useEffect, useRef, useState } from "react";
import { useChange, type Card, type VoucherMonth } from "../../api";
import { MiniCard } from "../../cards/MiniCard";
import { showToast } from "../../components/Toast";
import { formatMoney, formatReais } from "../../format";
import { addMoney, compareMoney, negate, typeMoney } from "../../money-input";
import { newId } from "../../new-id";
import {
  emptyForm,
  guessCategory,
  validateEntry,
  VOUCHER_CATEGORY,
  VOUCHER_METHOD,
} from "../../panels/entry-form";
import { lookOf, MAIN_CATEGORIES } from "../../ui/categories";
import { CategoryIcon } from "../../ui/CategoryIcon";
import { Icon } from "../../ui/Icon";
import { SelectMenu } from "../../ui/SelectMenu";

interface Props {
  today: string;
  cards: Card[];
  vale: VoucherMonth | null;
  onSaved: (category: string) => void;
}

const ZERO = "0.00";

/** One line to register a purchase of today. */
export function QuickEntry({ today, cards, vale, onSaved }: Props) {
  const change = useChange();
  const form = useRef<HTMLFormElement>(null);
  const amountInput = useRef<HTMLInputElement>(null);
  const [open, setOpen] = useState(false);
  const [amount, setAmount] = useState(ZERO);
  const [name, setName] = useState("");
  const [category, setCategory] = useState("Mercado");
  const [chosen, setChosen] = useState(false);
  const active = cards.filter((card) => !card.inactive_since && card.closing_day);
  const [picked, setPicked] = useState<string | null>(null);
  const method = picked ?? active[0]?.payment_method ?? "Pix";
  // The same until it is saved, so that trying again never registers it twice.
  const id = useRef(newId());

  const methods = [
    ...active.map((card) => ({
      value: card.payment_method,
      label: card.name,
      art: <MiniCard color={card.color} />,
    })),
    ...(vale ? [{ value: VOUCHER_METHOD, label: "Alelo", art: <MiniCard color="green" /> }] : []),
    { value: "Pix", label: "Pix", art: <PlainIcon name="pix" /> },
    { value: "Débito", label: "Débito", art: <PlainIcon name="debito" /> },
  ];

  const empty = amount === ZERO && !name;
  useEffect(() => {
    if (!open || !empty) return;
    const leave = (event: PointerEvent) => {
      if (!form.current!.contains(event.target as Node)) setOpen(false);
    };
    addEventListener("pointerdown", leave);
    return () => removeEventListener("pointerdown", leave);
  }, [open, empty]);

  function save() {
    if (change.isPending) return;
    if (compareMoney(amount, ZERO) <= 0) {
      amountInput.current!.focus();
      return showToast("Escreva quanto foi para lançar o gasto.", "error");
    }
    const entry = {
      ...emptyForm(today),
      amount,
      description: name.trim() || category,
      category,
      method,
    };
    const problem = Object.values(validateEntry(entry, vale))[0];
    if (problem) return showToast(problem, "error");
    const body = {
      id: id.current,
      kind: "single",
      description: entry.description,
      category,
      payment_method: method,
      amount,
      total_months: null,
      paid_before: 0,
      person: null,
      occurred_on: today,
    };
    change.mutate(
      { method: "POST", path: "expenses", body },
      {
        onSuccess: () => {
          id.current = newId();
          setAmount(ZERO);
          setName("");
          setChosen(false);
          setOpen(false);
          (document.activeElement as HTMLElement | null)?.blur();
          showToast(
            method === VOUCHER_METHOD && vale
              ? `Saiu do Alelo. O vale agora tem ${formatReais(addMoney(vale.balance, negate(amount)))}.`
              : "Gasto lançado.",
          );
          onSaved(category);
        },
        onError: (error) =>
          showToast(
            error.status === 422 ? error.message : "Não deu para salvar. Tente de novo.",
            "error",
          ),
      },
    );
  }

  return (
    <form
      ref={form}
      className={open ? "quick-entry shown" : "quick-entry"}
      aria-label="Lançar um gasto de hoje"
      noValidate
      onFocus={() => setOpen(true)}
      onSubmit={(event) => {
        event.preventDefault();
        save();
      }}
    >
      <label className="quick-amount">
        <span>Quanto foi?</span>
        <input
          ref={amountInput}
          inputMode="numeric"
          autoComplete="off"
          placeholder="R$ 0,00"
          value={amount === ZERO ? "" : formatMoney(amount)}
          onChange={(event) => setAmount(typeMoney(event.target.value))}
        />
      </label>
      <label className="quick-name">
        <span>O que foi?</span>
        <input
          className="quick-name-input"
          autoComplete="off"
          maxLength={200}
          placeholder="Ex.: pizza, gasolina"
          value={name}
          onChange={(event) => {
            setName(event.target.value);
            const guess = chosen ? null : guessCategory(event.target.value);
            if (guess) setCategory(guess);
          }}
        />
      </label>
      <div className="quick-categories" role="group" aria-label="Categoria">
        {MAIN_CATEGORIES.map((one) => (
          <button
            key={one}
            type="button"
            className={`tap cat-${lookOf(one).color}`}
            aria-label={one}
            aria-pressed={one === category}
            onClick={() => {
              setChosen(true);
              setCategory(one);
            }}
          >
            <CategoryIcon category={one} />
            <span>{one}</span>
          </button>
        ))}
      </div>
      <div className="quick-method">
        <SelectMenu
          label="Como pagou?"
          value={method}
          options={methods}
          onChange={(value) => {
            setPicked(value);
            if (value !== VOUCHER_METHOD) return;
            setChosen(true);
            setCategory(VOUCHER_CATEGORY);
          }}
        />
      </div>
      <button className="action-button save" disabled={change.isPending}>
        Lançar gasto
      </button>
    </form>
  );
}

function PlainIcon({ name }: { name: "pix" | "debito" }) {
  return (
    <span className="category-icon cat-plain">
      <Icon name={name} />
    </span>
  );
}
