import { useState, type FormEvent } from "react";
import { isExpense as isExpenseKind, isIncome, isInvestment, isSaving, useChange, useGet, type Entry, type EntryData, type Kind, type Options } from "../api";
import { monthAndYear, monthsBetween, parseMoney, today, toMoneyInput } from "../format";
import { Dialog } from "./Dialog";
import { LoadError } from "./LoadError";
import { showToast } from "./Toast";

const CARDS = ["Itaú", "Mercado Pago", "Nubank"];
const REPEATING: Kind[] = ["fixed", "fixed_income"];

function settledLabel(kind: Kind): string {
  if (isIncome(kind)) return "Já recebi";
  if (isSaving(kind)) return "Já guardei";
  return isInvestment(kind) ? "Já está confirmado" : "Já paguei";
}

/** What a new entry starts with, according to the button that opened the form. */
export interface EntryDefaults {
  kind?: Kind;
  description?: string;
  category?: string;
  payment_method?: string;
  date?: string;
  /** The name of the person becomes mandatory. */
  third_party?: boolean;
}

interface FormProps {
  /** Month on screen: the default date of a new entry and the reference to end a fixed one. */
  month: string;
  entry?: Entry;
  defaults?: EntryDefaults;
  options: Options;
  onDone: () => void;
}

function EntryForm({ month, entry, defaults, options, onDone }: FormProps) {
  const change = useChange();
  const [id] = useState(() => entry?.id ?? newId());
  const initialDate = entry
    ? dateInMonth(entry.start_month, entry.day)
    : (defaults?.date ?? (month === today().slice(0, 7) ? today() : `${month}-01`));
  const [kind, setKind] = useState<Kind>(entry?.kind ?? defaults?.kind ?? "single");
  const [description, setDescription] = useState(entry?.description ?? defaults?.description ?? "");
  const [amount, setAmount] = useState(entry ? toMoneyInput(entry.amount) : "");
  const [category, setCategory] = useState(entry?.category ?? defaults?.category ?? "");
  const [payment, setPayment] = useState(entry?.payment_method ?? defaults?.payment_method ?? "");
  const [date, setDate] = useState(initialDate);
  const [occurredOn, setOccurredOn] = useState(() => initialOccurredOn(entry, initialDate));
  const [total, setTotal] = useState(entry?.total_months?.toString() ?? "");
  const [paidBefore, setPaidBefore] = useState(entry?.paid_before.toString() ?? "0");
  const [person, setPerson] = useState(entry?.person ?? "");
  const [settled, setSettled] = useState(false);
  const [reimbursed, setReimbursed] = useState(false);
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const [error, setError] = useState("");

  const isExpense = isExpenseKind(kind);
  const hasPerson = isExpense && person.trim() !== "";
  const repeats = REPEATING.includes(kind);
  const categories = options.kinds.find((k) => k.value === kind)!.categories;

  function changeKind(next: Kind) {
    setKind(next);
    if (!options.kinds.find((k) => k.value === next)!.categories.includes(category)) {
      setCategory("");
    }
  }

  function read(): EntryData | null {
    const value = parseMoney(amount);
    if (value === null) {
      setError("Digite o valor como 1.234,56.");
      return null;
    }
    return {
      kind,
      description,
      category,
      payment_method: payment || null,
      amount: value,
      start_month: date.slice(0, 7),
      // A day 31 kept in a short month is shown as its last day, so preserve it if untouched.
      day: entry && date === initialDate ? entry.day : Number(date.slice(8, 10)),
      total_months: (kind === "installment" || repeats) && total ? Number(total) : null,
      paid_before: kind === "installment" ? Number(paidBefore || 0) : 0,
      person: hasPerson ? person : null,
      occurred_on: isExpense && !repeats ? occurredOn || null : null,
      saved_from: entry?.saved_from ?? null,
    };
  }

  const handlers = (message: string) => ({
    onSuccess: () => {
      showToast(message);
      onDone();
    },
    onError: (e: Error) => setError(e.message),
  });

  function save(event: FormEvent) {
    event.preventDefault();
    const data = read();
    if (!data) return;
    change.mutate(
      entry
        ? { method: "PUT", path: `entries/${id}`, body: data }
        : { method: "POST", path: "entries", body: { ...data, id, settled, reimbursed: hasPerson && reimbursed } },
      handlers(entry ? "Lançamento atualizado" : "Lançamento adicionado"),
    );
  }

  function endHere() {
    if (!entry) return;
    const { id: _id, last_month: _last, settled_count: _count, ...data } = entry;
    const months = monthsBetween(entry.start_month, month) + 1;
    change.mutate(
      { method: "PUT", path: `entries/${id}`, body: { ...data, total_months: months } },
      handlers("Lançamento encerrado"),
    );
  }

  const canEnd =
    entry &&
    REPEATING.includes(entry.kind) &&
    month >= entry.start_month &&
    (entry.last_month === null || month < entry.last_month);

  return (
    <form onSubmit={save}>
      <div className="fields">
        <label>
          Tipo
          <select value={kind} onChange={(e) => changeKind(e.target.value as Kind)}>
            {options.kinds.map((k) => (
              <option key={k.value} value={k.value}>
                {k.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          {kind === "installment" ? "Valor de cada parcela" : "Valor"}
          <input
            required
            inputMode="decimal"
            placeholder="0,00"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
          />
        </label>
        <label className="wide">
          Descrição
          <input
            required
            maxLength={200}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
        </label>
        <label>
          Categoria
          <select required value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="" disabled>
              Escolha
            </option>
            {categories.map((c) => (
              <option key={c} value={c}>
                {options.goal_names[c] ?? c}
              </option>
            ))}
          </select>
        </label>
        <label>
          {isExpense ? "Pagamento" : "Conta (opcional)"}
          <select
            required={isExpense}
            value={payment}
            onChange={(e) => setPayment(e.target.value)}
          >
            <option value="">{isExpense ? "Escolha" : "Nenhuma"}</option>
            {options.payment_methods.map((p) => (
              <option key={p}>{p}</option>
            ))}
          </select>
        </label>
        {isExpense && !repeats && (
          <label>
            Data do lançamento
            <input
              type="date"
              required={!entry}
              value={occurredOn}
              onChange={(e) => {
                // Most expenses are due on the day they happen, so both change together.
                if (date === occurredOn && e.target.value) setDate(e.target.value);
                setOccurredOn(e.target.value);
              }}
            />
          </label>
        )}
        <label>
          {kind === "installment" || repeats
            ? "Primeiro vencimento"
            : isExpense
              ? "Vencimento"
              : "Data"}
          <input type="date" required value={date} onChange={(e) => setDate(e.target.value)} />
        </label>
        {kind === "installment" && (
          <>
            <label>
              Total de parcelas
              <input
                type="number"
                required
                min={1}
                max={120}
                value={total}
                onChange={(e) => setTotal(e.target.value)}
              />
            </label>
            <label>
              Pagas antes dessa data
              <input
                type="number"
                min={0}
                max={119}
                value={paidBefore}
                onChange={(e) => setPaidBefore(e.target.value)}
              />
            </label>
          </>
        )}
        {repeats && (
          <label>
            Duração em meses
            <input
              type="number"
              min={1}
              max={120}
              placeholder="Sem fim"
              value={total}
              onChange={(e) => setTotal(e.target.value)}
            />
          </label>
        )}
        {isExpense && (
          <label>
            De quem é?
            <input
              list="people"
              required={defaults?.third_party}
              maxLength={80}
              placeholder={defaults?.third_party ? "Nome da pessoa" : "Da família"}
              value={person}
              onChange={(e) => setPerson(e.target.value)}
            />
            <datalist id="people">
              {options.people.map((p) => (
                <option key={p} value={p} />
              ))}
            </datalist>
          </label>
        )}
      </div>
      {isExpense && (
        <p className="hint">No cartão, o vencimento é o da fatura em que a compra entra.</p>
      )}
      {entry && (kind === "installment" || repeats) && (
        <p className="hint">
          As mudanças valem para todos os meses, inclusive os passados.
          {repeats && " Se só o valor mudou, encerre este lançamento e crie outro."}
        </p>
      )}
      {!entry && (
        <label className="check">
          <input type="checkbox" checked={settled} onChange={(e) => setSettled(e.target.checked)} />
          {settledLabel(kind)}
        </label>
      )}
      {!entry && hasPerson && (
        <label className="check">
          <input
            type="checkbox"
            checked={reimbursed}
            onChange={(e) => setReimbursed(e.target.checked)}
          />
          Já recebi o reembolso
        </label>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div className="actions">
        <button className="primary" disabled={change.isPending}>
          {entry ? "Salvar alterações" : "Adicionar"}
        </button>
        {canEnd && (
          <button type="button" disabled={change.isPending} onClick={endHere}>
            Encerrar em {monthAndYear(month)}
          </button>
        )}
        {entry &&
          (confirmingDelete ? (
            <button
              type="button"
              className="danger"
              disabled={change.isPending}
              onClick={() =>
                change.mutate(
                  { method: "DELETE", path: `entries/${id}` },
                  handlers("Lançamento excluído"),
                )
              }
            >
              Excluir de todos os meses
            </button>
          ) : (
            <button type="button" className="link" onClick={() => setConfirmingDelete(true)}>
              Excluir
            </button>
          ))}
      </div>
    </form>
  );
}

/** crypto.randomUUID only exists over HTTPS, and the site may run over HTTP at home. */
export function newId(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6]! & 0x0f) | 0x40;
  bytes[8] = (bytes[8]! & 0x3f) | 0x80;
  const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
  return hex.replace(/^(.{8})(.{4})(.{4})(.{4})(.{12})$/, "$1-$2-$3-$4-$5");
}

/** A new expense happened today at the latest, even when it is due in another month. */
function initialOccurredOn(entry: Entry | undefined, initialDate: string): string {
  if (!entry) return initialDate < today() ? initialDate : today();
  if (entry.occurred_on) return entry.occurred_on;
  const unknown = entry.kind === "installment" || CARDS.includes(entry.payment_method ?? "");
  return unknown ? "" : initialDate;
}

function dateInMonth(month: string, day: number): string {
  const last = new Date(Number(month.slice(0, 4)), Number(month.slice(5, 7)), 0).getDate();
  return `${month}-${String(Math.min(day, last)).padStart(2, "0")}`;
}

interface Props {
  month: string;
  entryId?: string;
  defaults?: EntryDefaults;
  onClose: () => void;
}

export function EntryDialog({ month, entryId, defaults, onClose }: Props) {
  const options = useGet<Options>("options");
  return (
    <Dialog title={entryId ? "Editar lançamento" : "Novo lançamento"} onClose={onClose}>
      {options.error && <LoadError query={options} />}
      {options.data &&
        (entryId ? (
          <ExistingEntry id={entryId} month={month} options={options.data} onDone={onClose} />
        ) : (
          <EntryForm
            month={month}
            defaults={defaults}
            options={options.data}
            onDone={onClose}
          />
        ))}
    </Dialog>
  );
}

function ExistingEntry({ id, ...props }: { id: string } & Omit<FormProps, "entry" | "defaults">) {
  // The form copies this data once, so it must never start from an outdated copy.
  const entry = useGet<Entry>(`entries/${id}`, { cached: false });
  if (entry.error) return <LoadError query={entry} />;
  return entry.data?.id === id ? <EntryForm entry={entry.data} {...props} /> : null;
}
