import { useState, type CSSProperties } from "react";
import { CardStack } from "../../cards/CardStack";
import { MiniCard } from "../../cards/MiniCard";
import { describe, type CardView } from "../../cards/view";
import { nameOfMonth, sumMoney } from "../../format";
import { MoneyText } from "../../ui/MoneyText";
import { StatusPill } from "../../ui/StatusPill";

interface Props {
  cards: CardView[];
  month: string;
  onOpen: (card: CardView, from: HTMLElement) => void;
  onAdd: () => void;
  /** Only when there is no voucher yet. */
  onAddVoucher?: () => void;
}

/** Every card in lines, beside the stack of them. */
export function CardsSummary({ cards, month, onOpen, onAdd, onAddVoucher }: Props) {
  const [raised, setRaised] = useState<string | null>(null);
  // The voucher is not an invoice: nobody has to pay it.
  const total = sumMoney(cards.filter((card) => !card.voucher).map((card) => card.amount));

  function open(card: CardView, line: HTMLElement) {
    const inStack = document.querySelector<HTMLElement>(
      `.cards-deck [data-id="${CSS.escape(card.id)}"]`,
    );
    onOpen(card, inStack?.offsetParent ? inStack : line);
  }

  return (
    <div className="cards-summary">
      <div>
        <header className="arrive">
          <div>
            <h1 className="small-title">Faturas de {nameOfMonth(month)}</h1>
            <p className="big-number">
              <MoneyText value={total} run={1100} />
            </p>
          </div>
          <button type="button" className="outline-button" onClick={onAdd}>
            Adicionar cartão
          </button>
        </header>
        <div className="card-lines">
          {cards.map((card, index) => (
            <button
              key={card.id}
              type="button"
              className="card-line arrive"
              style={{ "--i": index + 1 } as CSSProperties}
              aria-label={`${describe(card)}. Abrir`}
              onClick={(event) => open(card, event.currentTarget)}
              onPointerEnter={() => setRaised(card.id)}
              onPointerLeave={() => setRaised(null)}
              onFocus={() => setRaised(card.id)}
              onBlur={() => setRaised(null)}
            >
              <MiniCard color={card.color} />
              <span>
                <b>{card.name}</b>
                <small>{card.voucher ? `Saldo do vale. ${card.text}` : card.text}</small>
              </span>
              {card.status ? <StatusPill status={card.status} /> : <span />}
              <strong>
                <MoneyText value={card.amount} />
              </strong>
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M9 5l7 7-7 7" />
              </svg>
            </button>
          ))}
        </div>
        {onAddVoucher && (
          <button type="button" className="text-button add-voucher" onClick={onAddVoucher}>
            + Adicionar vale Alelo
          </button>
        )}
      </div>
      <CardStack
        cards={cards}
        className="card-stack cards-deck"
        raised={raised}
        onOpen={onOpen}
      />
    </div>
  );
}
