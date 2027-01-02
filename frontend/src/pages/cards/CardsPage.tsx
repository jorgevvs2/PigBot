import { useLayoutEffect, useRef, useState } from "react";
import { Navigate, useNavigate } from "react-router";
import type { Card, MonthData } from "../../api";
import { viewsOf, type CardView } from "../../cards/view";
import { motionAllowed } from "../../motion";
import { Scene } from "../../motion/Scene";
import { CardPanel } from "../../panels/CardPanel";
import { VoucherPanel } from "../../panels/VoucherPanel";
import { pathOf, pathOfCard } from "../../routes";
import { EmptyPage } from "../../ui/EmptyState";
import { CardsSummary } from "./CardsSummary";
import { InactiveCards } from "./InactiveCards";
import { OpenCard } from "./OpenCard";
import { Receivables } from "./Receivables";
import { UpcomingInstallments } from "./UpcomingInstallments";

interface Props {
  month: string;
  data: MonthData;
  cards: Card[];
  /** The one in the address, if any. */
  open?: string;
}

interface Flight {
  id: string;
  from: DOMRect;
}

export function CardsPage({ month, data, cards, open }: Props) {
  const navigate = useNavigate();
  const [panel, setPanel] = useState<"add" | "edit" | "voucher" | null>(null);
  const flight = useRef<Flight | null>(null);
  const page = useRef<HTMLDivElement>(null);

  const views = viewsOf(cards, month, data);
  const shown = views.find((view) => view.id === open);
  const inactive = cards.filter((card) => card.inactive_since);
  const list = pathOf(month, "cartoes");

  function openCard(card: CardView, element: HTMLElement) {
    flight.current = { id: card.id, from: element.getBoundingClientRect() };
    navigate(pathOfCard(month, card.id));
  }
  function goBack(from: DOMRect) {
    flight.current = { id: shown!.id, from };
    navigate(list);
  }

  // Back in the list, the card returns to its place in the stack.
  useLayoutEffect(() => {
    const back = flight.current;
    if (open || !back) return;
    flight.current = null;
    scrollTo(0, 0);
    returnToStack(page.current!, back);
  }, [open]);

  const panels = (
    <>
      {panel === "add" && <CardPanel month={month} data={data} onClose={() => setPanel(null)} />}
      {panel === "edit" && shown && (
        <CardPanel
          card={cards.find((card) => card.payment_method === shown.id)}
          month={month}
          data={data}
          onClose={() => setPanel(null)}
          onInactive={() => navigate(list)}
        />
      )}
      {panel === "voucher" && (
        <VoucherPanel month={month} data={data} onClose={() => setPanel(null)} />
      )}
    </>
  );

  if (open && !shown) return <Navigate to={list} replace />;
  if (!cards.length && !data.vale) {
    return (
      <div className="page">
        <EmptyPage
          mood="neutral"
          title="Nenhum cartão por aqui"
          text="Adicione o primeiro para acompanhar a fatura, as parcelas e o que outras pessoas têm para devolver."
        >
          <button type="button" className="solid-button" onClick={() => setPanel("add")}>
            Adicionar cartão
          </button>
          <button type="button" className="text-button" onClick={() => setPanel("voucher")}>
            Adicionar vale Alelo
          </button>
        </EmptyPage>
        {panels}
      </div>
    );
  }
  return (
    <div ref={page} className="page cards-page">
      <Scene
        name="cards/top"
        className={`band cards-top${shown ? ` one-card card-${shown.color}` : ""}`}
      >
        <i className="card-light" aria-hidden="true" />
        {shown ? (
          <OpenCard
            key={shown.id}
            card={shown}
            data={data}
            month={month}
            from={flight.current?.id === shown.id ? flight.current.from : null}
            onBack={goBack}
            onEdit={() => setPanel(shown.voucher ? "voucher" : "edit")}
          />
        ) : (
          <CardsSummary
            cards={views}
            month={month}
            onOpen={openCard}
            onAdd={() => setPanel("add")}
            onAddVoucher={data.vale ? undefined : () => setPanel("voucher")}
          />
        )}
      </Scene>
      <Scene name="cards/after" className="section cards-after">
        <UpcomingInstallments months={data.upcoming_installments} now={month} />
        <Receivables items={data.receivables} cards={cards} today={data.today} />
      </Scene>
      {inactive.length > 0 && <InactiveCards cards={inactive} today={data.today} />}
      {panels}
    </div>
  );
}

function returnToStack(page: HTMLElement, { id, from }: Flight) {
  const buttons = [...page.querySelectorAll<HTMLElement>(".cards-deck .deck button")];
  const card = buttons.find((button) => button.dataset.id === id);
  if (!card) return;
  card.focus({ preventScroll: true });
  if (!motionAllowed()) return;
  const to = card.getBoundingClientRect();
  const x = from.left + from.width / 2 - to.left - to.width / 2;
  const y = from.top + from.height / 2 - to.top - to.height / 2;
  for (const button of buttons) {
    const rest = getComputedStyle(button).transform;
    if (button === card) {
      button.animate(
        [
          {
            transform: `translate(${x}px, ${y}px) ${rest} scale(${from.width / to.width})`,
            zIndex: 9,
          },
          { transform: rest, zIndex: 9 },
        ],
        { duration: 600, easing: "cubic-bezier(.4,.1,.2,1)" },
      );
    } else {
      button.animate(
        [
          { opacity: 0, transform: `${rest} translateY(40px)` },
          { opacity: 1, transform: rest },
        ],
        { duration: 380, easing: "ease-out" },
      );
    }
  }
}
