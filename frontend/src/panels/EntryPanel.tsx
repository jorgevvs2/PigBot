import { useRef, useState } from "react";
import {
  isExpense,
  isSaving,
  useGet,
  type Card,
  type Entry,
  type EntryData,
  type Kind,
  type MonthData,
  type Options,
} from "../api";
import {
  currentMonth,
  dateInMonth,
  monthAndYear,
  monthsBetween,
  today,
} from "../format";
import { newId } from "../new-id";
import { CategoryIcon } from "../ui/CategoryIcon";
import { Chips } from "../ui/Chips";
import { FieldError, TextInput } from "../ui/Field";
import { Icon } from "../ui/Icon";
import { MoneyInput } from "../ui/MoneyInput";
import { MoneyText } from "../ui/MoneyText";
import { SelectMenu } from "../ui/SelectMenu";
import { focusFirstError, SidePanel } from "../ui/SidePanel";
import { EXPENSE_CATEGORIES } from "../ui/categories";
import { DeleteButton } from "./DeleteButton";
import {
  emptyForm,
  guessCategory,
  personOf,
  previewAfter,
  validateEntry,
  VOUCHER_CATEGORY,
  VOUCHER_METHOD,
  type EntryForm,
} from "./entry-form";
import { useSave } from "./use-save";

const NEW_KINDS: { value: Kind; label: string }[] = [
  { value: "single", label: "Gasto único" },
  { value: "fixed", label: "Fixo" },
  { value: "installment", label: "Parcelado" },
  { value: "income", label: "Dinheiro extra" },
];
const OTHER_METHODS = ["Pix", "Débito", "Dinheiro", "Boleto", "Transferência"];
const FAMILY = "family";
const SOMEBODY = "new";

interface Props {
  /** The month on screen, in which a fixed expense may end. */
  month: string;
  entryId?: string;
  onClose: () => void;
}

export function EntryPanel({ entryId, ...props }: Props) {
  const options = useGet<Options>("options");
  const cards = useGet<Card[]>("cards");
  const now = useGet<MonthData>(`months/${currentMonth()}`);
  // The form copies this data once, so it must never start from an outdated copy.
  const entry = useGet<Entry>(entryId ? `entries/${entryId}` : "me", { cached: false });
  const failed = [options, cards, now, entry].find((query) => query.error);

  if (!options.data || !cards.data || !now.data || !entry.data || failed) {
    const title = entryId ? "Editar lançamento" : "Novo lançamento";
    return (
      <SidePanel title={title} onClose={props.onClose}>
        {failed ? (
          <p role="alert">Não conseguimos buscar os dados. Feche e tente de novo.</p>
        ) : (
          <p className="support">Buscando…</p>
        )}
      </SidePanel>
    );
  }
  const shared = { ...props, people: options.data.people, cards: cards.data, now: now.data };
  if (!entryId) return <Form {...shared} />;
  return entry.data.id === entryId ? <Form {...shared} entry={entry.data} /> : null;
}

interface FormProps extends Omit<Props, "entryId"> {
  entry?: Entry;
  people: string[];
  cards: Card[];
  now: MonthData;
}

/** The day to show in an existing entry. "" when only its invoice is known. */
function dayOfEntry(entry: Entry, cards: Card[]): string {
  if (entry.occurred_on) return entry.occurred_on;
  const onCard = cards.some((card) => card.payment_method === entry.payment_method);
  const unknown = isExpense(entry.kind) && (onCard || entry.kind === "installment");
  return unknown ? "" : dateInMonth(entry.start_month, entry.day);
}

function formOf(entry: Entry, cards: Card[]): EntryForm {
  return {
    kind: entry.kind,
    amount: entry.amount,
    description: entry.description,
    category: entry.category,
    method: entry.payment_method ?? "",
    person: entry.person ?? "",
    newPerson: "",
    date: dayOfEntry(entry, cards),
    total: entry.total_months?.toString() ?? "",
    paidBefore: entry.paid_before.toString(),
  };
}

function Form({ month, entry, people, cards, now, onClose }: FormProps) {
  const { panel, save, failure, saving } = useSave();
  const [id] = useState(() => entry?.id ?? newId());
  const [form, setForm] = useState(() => {
    if (entry) return formOf(entry, cards);
    const first = cards.find((card) => !card.inactive_since && card.closing_day);
    return { ...emptyForm(now.today), method: first?.payment_method ?? "Pix" };
  });
  const [started] = useState(form);
  const [checked, setChecked] = useState(false);
  const categoryChosen = useRef(Boolean(entry));
  const body = useRef<HTMLDivElement>(null);

  const expense = isExpense(form.kind);
  // Savings and investments have other panels. Here they only change what is simple.
  const simple = !expense;
  const unknownDay = Boolean(entry) && started.date === "";
  const sameVoucherPurchase =
    entry?.payment_method === VOUCHER_METHOD && form.amount === started.amount;
  const vale = sameVoucherPurchase ? null : now.vale;
  const found = validateEntry(simple ? { ...form, kind: "income" } : form, vale);
  if (unknownDay && !form.date) delete found.date;
  const errors = checked ? found : {};
  const preview = entry ? null : previewAfter(form, now.money, now.vale, now.today);

  const set = (changes: Partial<EntryForm>) => setForm((before) => ({ ...before, ...changes }));

  function describe(description: string) {
    const guess = categoryChosen.current ? null : guessCategory(description);
    set({ description, ...(guess && form.method !== VOUCHER_METHOD && { category: guess }) });
  }

  function request() {
    const common = {
      kind: form.kind,
      description: form.description.trim(),
      category: form.category,
      amount: form.amount,
    };
    if (expense) {
      const purchase = {
        ...common,
        payment_method: form.method,
        person: personOf(form),
        occurred_on: form.date || null,
        total_months:
          form.kind === "installment"
            ? Number(form.total)
            : form.kind === entry?.kind
              ? entry.total_months
              : null,
        paid_before: form.kind === "installment" ? Number(form.paidBefore) : 0,
      };
      return entry
        ? ({ method: "PUT", path: `expenses/${id}`, body: purchase } as const)
        : ({ method: "POST", path: "expenses", body: { ...purchase, id } } as const);
    }
    const date = { start_month: form.date.slice(0, 7), day: Number(form.date.slice(8)) };
    if (!entry) {
      const extra = { ...common, ...date, id, category: "Outras", settled: form.date <= today() };
      return { method: "POST", path: "entries", body: extra } as const;
    }
    const { id: _id, last_month: _last, settled_count: _count, ...kept } = entry;
    const moved = form.date !== started.date;
    const data: EntryData = {
      ...kept,
      ...common,
      // A day 31 is shown as the last one of a short month, and stays 31 if nobody changes it.
      ...(moved && { ...date, occurred_on: kept.occurred_on && form.date }),
    };
    return { method: "PUT", path: `entries/${id}`, body: data } as const;
  }

  function submit() {
    setChecked(true);
    if (Object.keys(found).length) return focusFirstError(body.current);
    const message = entry
      ? "Mudanças salvas."
      : expense && personOf(form)
        ? "Salvo. Como é de outra pessoa, não sai do nosso dinheiro."
        : "Lançamento salvo.";
    save(request(), message);
  }

  function endHere() {
    const { id: _id, last_month: _last, settled_count: _count, ...kept } = entry!;
    const months = monthsBetween(entry!.start_month, month) + 1;
    save(
      { method: "PUT", path: `entries/${id}`, body: { ...kept, total_months: months } },
      `Encerrado em ${monthAndYear(month)}.`,
    );
  }
  const repeats = entry?.kind === "fixed" || entry?.kind === "fixed_income";
  const canEnd =
    repeats &&
    month >= entry.start_month &&
    (entry.last_month === null || month < entry.last_month);

  const methods = [
    ...cards
      .filter((card) => !card.inactive_since || card.payment_method === started.method)
      .map((card) => ({ value: card.payment_method, label: card.name })),
    ...(now.vale || started.method === VOUCHER_METHOD
      ? [{ value: VOUCHER_METHOD, label: "Alelo" }]
      : []),
    ...OTHER_METHODS.map((value) => ({ value, label: value })),
  ];
  // Only an old entry has one that is not offered.
  if (started.method && !methods.some(({ value }) => value === started.method)) {
    methods.push({ value: started.method, label: started.method });
  }

  const title = !entry
    ? "Novo lançamento"
    : entry.kind === "fixed_income"
      ? "Editar salário"
      : "Editar lançamento";
  const amountLabel =
    form.kind === "installment"
      ? "Quanto é cada parcela?"
      : isSaving(form.kind)
        ? "Quanto guardamos?"
        : "Quanto foi?";
  const dateLabel = repeats || form.kind === "fixed" ? "Quando começou?" : "Quando foi?";

  return (
    <SidePanel ref={panel} title={title} onClose={onClose} onSubmit={submit} failure={failure}>
      <div ref={body} className="panel-fields">
        {(!entry || expense) && (
          <Chips
            label="Tipo"
            options={entry ? NEW_KINDS.filter(({ value }) => value !== "income") : NEW_KINDS}
            value={form.kind}
            onChange={(kind) => set({ kind })}
          />
        )}
        <MoneyInput
          big
          label={amountLabel}
          value={form.amount}
          onChange={(amount) => set({ amount })}
          error={errors.amount}
        />
        <TextInput
          label="O que foi?"
          value={form.description}
          onChange={describe}
          error={errors.description}
          maxLength={200}
        />
        {form.kind === "installment" && (
          <div className="pair">
            <TextInput
              label="Em quantas vezes?"
              type="number"
              min={1}
              max={120}
              value={form.total}
              onChange={(total) => set({ total })}
              error={errors.total}
            />
            <TextInput
              label="Quantas já foram pagas?"
              type="number"
              min={0}
              max={119}
              value={form.paidBefore}
              onChange={(paidBefore) => set({ paidBefore })}
              error={errors.paidBefore}
            />
          </div>
        )}
        <div>
          <TextInput
            label={dateLabel}
            type="date"
            value={form.date}
            onChange={(date) => set({ date })}
            error={errors.date}
          />
          {unknownDay && !form.date && (
            <p className="support hint">Data da compra não informada. Só sabemos a fatura.</p>
          )}
        </div>
        {expense && (
          <>
            <div className="pair">
              <div>
                <SelectMenu
                  label="Categoria"
                  value={form.category}
                  options={EXPENSE_CATEGORIES.map((category) => ({
                    value: category,
                    label: category,
                    art: <CategoryIcon category={category} />,
                  }))}
                  onChange={(category) => {
                    categoryChosen.current = true;
                    set({ category });
                  }}
                />
                <FieldError id="category-error" text={errors.category} />
              </div>
              <SelectMenu
                label="De quem é?"
                value={form.person === null ? SOMEBODY : form.person || FAMILY}
                options={[
                  {
                    value: FAMILY,
                    label: "Da família",
                    art: <WhoIcon name="pessoas" />,
                  },
                  ...people.map((person) => ({
                    value: person,
                    label: `De ${person}`,
                    art: <WhoIcon name="pessoa" />,
                  })),
                  { value: SOMEBODY, label: "Outra pessoa", art: <WhoIcon name="pessoa" /> },
                ]}
                onChange={(who) =>
                  set({ person: who === FAMILY ? "" : who === SOMEBODY ? null : who })
                }
              />
            </div>
            {form.person === null && (
              <TextInput
                label="Qual é o nome?"
                value={form.newPerson}
                onChange={(newPerson) => set({ newPerson })}
                error={errors.newPerson}
                maxLength={80}
              />
            )}
            <div>
              <Chips
                label="Como pagou?"
                showLabel
                options={methods}
                value={form.method}
                onChange={(method) =>
                  set({
                    method,
                    ...(method === VOUCHER_METHOD && { category: VOUCHER_CATEGORY }),
                  })
                }
              />
              <FieldError id="method-error" text={errors.method} />
            </div>
          </>
        )}
        {preview && (
          <div className="after" role="status">
            <span>{preview.label}</span>
            <strong>
              <MoneyText value={preview.amount} run={450} />
            </strong>
          </div>
        )}
        {entry && (repeats || entry.kind === "installment") && (
          <p className="support hint">
            As mudanças valem para todos os meses, inclusive os que já passaram.
            {canEnd && " Se só o valor mudou, encerre este lançamento e crie outro."}
          </p>
        )}
      </div>
      <div className="panel-foot">
        <button className="action-button save" disabled={saving}>
          {failure ? "Tentar de novo" : entry ? "Salvar mudanças" : "Salvar lançamento"}
        </button>
        {canEnd && (
          <button type="button" className="text-button" disabled={saving} onClick={endHere}>
            Encerrar em {monthAndYear(month)}
          </button>
        )}
        {entry && (
          <DeleteButton
            label="Excluir"
            warning={
              repeats || entry.kind === "installment"
                ? "Ele sai de todos os meses, inclusive os que já passaram."
                : "Ele sai das contas do mês."
            }
            confirm="Excluir de vez"
            disabled={saving}
            onConfirm={() =>
              save({ method: "DELETE", path: `entries/${id}` }, "Lançamento excluído.")
            }
          />
        )}
      </div>
    </SidePanel>
  );
}

function WhoIcon({ name }: { name: "pessoa" | "pessoas" }) {
  return (
    <span className="category-icon cat-plain">
      <Icon name={name} />
    </span>
  );
}
