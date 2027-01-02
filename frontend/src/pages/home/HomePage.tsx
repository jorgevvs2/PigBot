import { useRef, useState } from "react";
import type { Card, MonthData } from "../../api";
import { CardPurchases } from "../../cards/CardPurchases";
import { CardStack } from "../../cards/CardStack";
import { CardState } from "../../cards/CardState";
import { viewsOf } from "../../cards/view";
import { currentMonth } from "../../format";
import { Scene } from "../../motion/Scene";
import { CardPurchasesPanel, type Origin } from "../../panels/CardPurchasesPanel";
import type { PigbotHandle } from "../../pigbot/PigbotWindow";
import { pathOf } from "../../routes";
import { Hero } from "./Hero";
import { KindBars } from "./KindBars";
import { QuickEntry } from "./QuickEntry";
import { Remarks } from "./Remarks";
import { shownSpending, SpendingSection } from "./SpendingSection";

interface Props {
  month: string;
  data: MonthData;
  /** The month of today, to which a quick entry goes. */
  now: MonthData;
  cards: Card[];
}

export const pathOfCard = (month: string, card: string) =>
  pathOf(month, "cartoes").replace("/cartoes", `/cartoes/${encodeURIComponent(card)}`);

export function HomePage({ month, data, now, cards }: Props) {
  const pig = useRef<PigbotHandle>(null);
  const [chosen, setChosen] = useState("Mercado");
  const [opened, setOpened] = useState<{ id: string; origin: Origin } | null>(null);
  const views = viewsOf(cards, month, data);
  const openedView = views.find((view) => view.id === opened?.id);
  const rows = shownSpending(data.spending);

  return (
    <div className="page home-page">
      <QuickEntry today={now.today} cards={cards} vale={now.vale} onSaved={setChosen} />
      <Hero
        data={data}
        month={month}
        cards={views}
        pig={pig}
        onCard={(card, element, tilt) => setOpened({ id: card.id, origin: { element, tilt } })}
      />
      <div className="home-columns">
        <SpendingSection
          month={month}
          rows={rows}
          spent={data.money.spent}
          chosen={rows.some((row) => row.category === chosen) ? chosen : "Mercado"}
          onChoose={setChosen}
        />
        <KindBars kinds={data.kinds} spent={data.money.spent} />
        {views.length > 0 && (
          <Scene name="home/cards" className="section phone-cards">
            <header className="arrive">
              <h2>Nossos cartões</h2>
            </header>
            <CardStack
              key={month === currentMonth() ? "now" : month}
              className="card-stack home-deck"
              cards={views}
            >
              {(front) => (
                <>
                  <CardState card={front} className="changed" />
                  <CardPurchases
                    card={front}
                    data={data}
                    month={month}
                    limit={4}
                    path={pathOfCard(month, front.id)}
                  />
                </>
              )}
            </CardStack>
          </Scene>
        )}
        <Remarks
          remarks={data.remarks}
          month={month}
          today={data.today}
          onPick={(category) => {
            pig.current?.play("wave");
            if (category) setChosen(category);
          }}
        />
      </div>
      {opened && openedView && (
        <CardPurchasesPanel
          card={openedView}
          origin={opened.origin}
          data={data}
          month={month}
          path={pathOfCard(month, openedView.id)}
          onClose={() => setOpened(null)}
        />
      )}
    </div>
  );
}
