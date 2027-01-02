import { useState } from "react";
import { useChange, type Card } from "../../api";
import { showToast } from "../../components/Toast";
import { monthAndYear, nameOfMonth } from "../../format";
import { Scene } from "../../motion/Scene";
import { OldPurchasesPanel } from "../../panels/OldPurchasesPanel";

export function InactiveCards({ cards, today }: { cards: Card[]; today: string }) {
  const [opened, setOpened] = useState<Card | null>(null);
  const change = useChange();

  function since(date: string): string {
    const month = date.slice(0, 7);
    return date.slice(0, 4) === today.slice(0, 4) ? nameOfMonth(month) : monthAndYear(month);
  }
  const reactivate = (card: Card) =>
    change.mutate(
      {
        method: "PUT",
        path: `cards/${encodeURIComponent(card.payment_method)}/active`,
        body: { active: true },
      },
      {
        onSuccess: () => showToast(`${card.name} voltou para a lista.`),
        onError: () => showToast("Não deu para salvar. Tente de novo.", "error"),
      },
    );

  return (
    <Scene name="cards/inactive" className="section inactive-cards">
      <h3 className="arrive">{cards.length === 1 ? "Cartão inativo" : "Cartões inativos"}</h3>
      <p className="support arrive">
        Saem da lista, mas as compras continuam no histórico.
      </p>
      <div className="arrive">
        {cards.map((card) => (
          <div key={card.payment_method} className="inactive-card">
            <i />
            <div>
              <b>{card.name}</b>
              <span className="support">Inativo desde {since(card.inactive_since!)}</span>
            </div>
            <button type="button" className="outline-button" onClick={() => setOpened(card)}>
              Ver compras
            </button>
            <button
              type="button"
              className="outline-button"
              disabled={change.isPending}
              onClick={() => reactivate(card)}
            >
              Reativar
            </button>
          </div>
        ))}
      </div>
      {opened && <OldPurchasesPanel card={opened} onClose={() => setOpened(null)} />}
    </Scene>
  );
}
