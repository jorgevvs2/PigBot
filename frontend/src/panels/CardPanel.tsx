import { useRef, useState } from "react";
import type { Card, CardColor, MonthData } from "../api";
import { FlatCard } from "../cards/FlatCard";
import { viewOfCard } from "../cards/view";
import { nameOfMonth } from "../format";
import { newId } from "../new-id";
import { TextInput } from "../ui/Field";
import { focusFirstError, SidePanel } from "../ui/SidePanel";
import { isDay, validateCard, type CardForm } from "./card-form";
import { useSave } from "./use-save";

const COLORS: { value: CardColor; label: string }[] = [
  { value: "orange", label: "Laranja" },
  { value: "blue", label: "Azul" },
  { value: "yellow", label: "Amarelo" },
  { value: "purple", label: "Roxo" },
  { value: "green", label: "Verde" },
];

interface Props {
  /** Without it, the panel adds a new one. */
  card?: Card;
  month: string;
  data: MonthData;
  onClose: () => void;
  /** After the card leaves the list. */
  onInactive?: () => void;
}

export function CardPanel({ card, month, data, onClose, onInactive }: Props) {
  const { panel, save, failure, saving } = useSave();
  const [id] = useState(newId);
  const [form, setForm] = useState<CardForm>({
    name: card?.name ?? "",
    bank: card?.bank ?? "",
    color: card?.color ?? "blue",
    closing: card?.closing_day?.toString() ?? "",
    due: card?.due_day?.toString() ?? "",
  });
  const [checked, setChecked] = useState(false);
  const body = useRef<HTMLDivElement>(null);
  const found = validateCard(form);
  const errors = checked ? found : {};
  const set = (changes: Partial<CardForm>) => setForm((before) => ({ ...before, ...changes }));
  const path = card && `cards/${encodeURIComponent(card.payment_method)}`;

  function submit() {
    setChecked(true);
    if (Object.keys(found).length) return focusFirstError(body.current);
    const fields = {
      name: form.name.trim(),
      bank: form.bank.trim(),
      color: form.color,
      closing_day: form.closing ? Number(form.closing) : null,
      due_day: form.due ? Number(form.due) : null,
    };
    if (path) save({ method: "PUT", path, body: fields }, "Mudanças salvas.");
    else save({ method: "POST", path: "cards", body: { ...fields, id } }, "Cartão adicionado.");
  }

  return (
    <SidePanel
      ref={panel}
      title={card ? "Editar cartão" : "Adicionar cartão"}
      onClose={onClose}
      onSubmit={submit}
      failure={failure}
    >
      <FlatCard
        name={form.name.trim() || "Nome do cartão"}
        color={form.color}
        caption={`Fatura de ${nameOfMonth(month)}`}
        amount={card ? viewOfCard(card, month, data).amount : "0.00"}
      />
      <div ref={body} className="panel-fields">
        <div className="pair">
          <TextInput
            label="Nome do cartão"
            value={form.name}
            onChange={(name) => set({ name })}
            error={errors.name}
            maxLength={80}
          />
          <TextInput
            label="Banco"
            value={form.bank}
            onChange={(bank) => set({ bank })}
            error={errors.bank}
            maxLength={80}
          />
        </div>
        <fieldset className="card-colors">
          <legend className="field-label">Cor do cartão</legend>
          <div>
            {COLORS.map(({ value, label }) => (
              <input
                key={value}
                type="radio"
                name="card-color"
                className={`card-${value}`}
                aria-label={label}
                checked={form.color === value}
                onChange={() => set({ color: value })}
              />
            ))}
          </div>
        </fieldset>
        <div>
          <div className="pair">
            <TextInput
              label="Fecha todo dia"
              type="number"
              min={1}
              max={31}
              value={form.closing}
              onChange={(closing) => set({ closing })}
              error={errors.closing}
            />
            <TextInput
              label="Vence todo dia"
              type="number"
              min={1}
              max={31}
              value={form.due}
              onChange={(due) => set({ due })}
              error={errors.due}
            />
          </div>
          {isDay(form.closing) && (
            <p className="support hint">
              Compras feitas a partir do dia {Number(form.closing)} entram na fatura seguinte.
              {card && " As compras já lançadas continuam na fatura em que estão."}
            </p>
          )}
        </div>
      </div>
      <div className="panel-foot">
        <button className="action-button save" disabled={saving}>
          {failure ? "Tentar de novo" : card ? "Salvar mudanças" : "Adicionar cartão"}
        </button>
        {card && (
          <>
            <button
              type="button"
              className="text-button"
              disabled={saving}
              onClick={() =>
                save(
                  { method: "PUT", path: `${path}/active`, body: { active: false } },
                  "Cartão inativo.",
                  onInactive,
                )
              }
            >
              Deixar cartão inativo
            </button>
            <p className="support hint">
              As compras antigas continuam no histórico. Dá para reativar quando quiserem.
            </p>
          </>
        )}
      </div>
    </SidePanel>
  );
}
