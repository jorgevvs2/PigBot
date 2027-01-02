import { useLayoutEffect, useRef } from "react";
import { Link } from "react-router";
import { useChange, type MonthData } from "../../api";
import { Card3D, type CardHandle } from "../../cards/Card3D";
import { CardState } from "../../cards/CardState";
import type { CardView } from "../../cards/view";
import { showToast } from "../../components/Toast";
import { motionAllowed } from "../../motion";
import { pathOf } from "../../routes";
import { Invoice } from "./Invoice";

interface Props {
  card: CardView;
  data: MonthData;
  month: string;
  /** Where the card was in the stack, if it came from there. */
  from: DOMRect | null;
  onBack: (from: DOMRect) => void;
  onEdit: () => void;
}

export function OpenCard({ card, data, month, from, onBack, onEdit }: Props) {
  const handle = useRef<CardHandle>(null);
  const place = useRef<HTMLDivElement>(null);
  const back = useRef<HTMLButtonElement>(null);
  const change = useChange();
  const { invoice } = card;
  const canPay = invoice && invoice.status !== "paid" && invoice.entries.length > 0;

  const goBack = () => onBack(handle.current!.element.getBoundingClientRect());
  const latestGoBack = useRef(goBack);
  useLayoutEffect(() => void (latestGoBack.current = goBack));

  useLayoutEffect(() => {
    if (!from) return;
    scrollTo(0, 0);
    back.current!.focus({ preventScroll: true });
    if (!motionAllowed()) return;
    const to = place.current!.getBoundingClientRect();
    const x = from.left + from.width / 2 - to.left - to.width / 2;
    const y = from.top + from.height / 2 - to.top - to.height / 2;
    const flight = place.current!.animate(
      [
        { transform: `translate(${x}px, ${y}px) scale(${from.width / to.width})` },
        { transform: "none" },
      ],
      { duration: 700, easing: "cubic-bezier(.3,.8,.25,1)" },
    );
    const { tilt } = handle.current!;
    // It takes one turn on the way, and settles by itself.
    tilt.place({ rx: 0, ry: -360, rz: 0, z: 0 });
    tilt.aim();
    tilt.flash(620);
    return () => flight.cancel();
    // Only when it opens.
  }, []);

  useLayoutEffect(() => {
    function leave(event: KeyboardEvent) {
      if (event.key !== "Escape" || event.defaultPrevented) return;
      if (document.querySelector("dialog[open], :popover-open")) return;
      latestGoBack.current();
    }
    addEventListener("keydown", leave);
    return () => removeEventListener("keydown", leave);
  }, []);

  function pay() {
    change.mutate(
      {
        method: "PUT",
        path: `invoices/${encodeURIComponent(card.id)}/${invoice!.month}`,
        body: { paid: true },
      },
      {
        onSuccess: () => {
          showToast("Fatura marcada como paga.");
          back.current?.focus({ preventScroll: true });
        },
        onError: () => showToast("Não deu para salvar. Tente de novo.", "error"),
      },
    );
  }

  return (
    <div className="open-card">
      <div className="open-card-side">
        <button ref={back} type="button" className="back" onClick={goBack}>
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M15 5l-7 7 7 7" />
          </svg>
          Todos os cartões
        </button>
        <div className="open-card-3d">
          <h1 className="visually-hidden">{card.voucher ? "Vale Alelo" : card.name}</h1>
          <div ref={place} className="card-item">
            <Card3D ref={handle} card={card} />
          </div>
        </div>
        <div className="open-card-info">
          <CardState key={card.status} card={card} />
          <div className="buttons">
            {card.voucher && (
              <Link
                className="outline-button"
                to={pathOf(month, "movimentacoes", new URLSearchParams({ aba: "alelo" }))}
              >
                Ver em Movimentações
              </Link>
            )}
            {canPay && (
              <button
                type="button"
                className={invoice.status === "late" ? "solid-button" : "outline-button"}
                disabled={change.isPending}
                onClick={pay}
              >
                Marcar fatura como paga
              </button>
            )}
            <button type="button" className="text-button" onClick={onEdit}>
              {card.voucher ? "Editar vale" : "Editar cartão"}
            </button>
          </div>
        </div>
      </div>
      <Invoice card={card} data={data} month={month} />
    </div>
  );
}
