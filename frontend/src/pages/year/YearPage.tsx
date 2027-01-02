import { useState, type CSSProperties } from "react";
import { useNavigate } from "react-router";
import type { MonthMoney, YearOverview } from "../../api";
import { addMonths, nameOfMonth } from "../../format";
import { Scene } from "../../motion/Scene";
import { isShownMonth, pathOf } from "../../routes";
import { EmptyPage } from "../../ui/EmptyState";
import { MoneyText } from "../../ui/MoneyText";
import { CategoryTiles } from "./CategoryTiles";
import { GoodToKnow } from "./GoodToKnow";
import { Groups } from "./Groups";
import { MonthTable } from "./MonthTable";
import { MonthTiles } from "./MonthTiles";
import { NextMonths } from "./NextMonths";
import { Timeline } from "./Timeline";
import type { YearTime } from "./year-text";

interface Props {
  /** The month that the menu keeps. Its year may still be loading. */
  month: string;
  overview: YearOverview;
}

const hasSomething = (month: MonthMoney) =>
  [month.received, month.spent, month.saved, month.salary].some((value) => Number(value) !== 0);

export function YearPage({ month, overview }: Props) {
  const navigate = useNavigate();
  const [table, setTable] = useState(false);
  const { year, today } = overview;
  const thisYear = Number(today.slice(0, 4));
  const time: YearTime = year < thisYear ? "past" : year > thisYear ? "future" : "current";

  // The same month of the other year, so the menu keeps the place.
  const shift = (years: number) => addMonths(`${year}-${month.slice(5)}`, years * 12);
  const canGo = (years: number) => isShownMonth(shift(years));
  const go = (years: number) => navigate(pathOf(shift(years), "ano"));

  const bar = (
    <div className="month-bar arrive">
      <button
        type="button"
        className="tap"
        aria-label="Ano anterior"
        disabled={!canGo(-1)}
        onClick={() => go(-1)}
      >
        ‹
      </button>
      <h1 key={year} className="month-name year-name" aria-live="polite">
        {year} {time === "current" && <span>até {fullDay(today)}</span>}
        {time === "future" && <span>só o que já está certo</span>}
      </h1>
      <button
        type="button"
        className="tap"
        aria-label="Próximo ano"
        disabled={!canGo(1)}
        onClick={() => go(1)}
      >
        ›
      </button>
    </div>
  );

  if (!overview.months.some(hasSomething)) {
    const other = time === "past" ? thisYear : year - 1;
    return (
      <div className="page year-page">
        <EmptyPage
          mood="neutral"
          title={time === "past" ? `Nada por aqui em ${year}` : `${year} está só começando`}
          text="Os totais e as categorias aparecem quando o ano tiver os primeiros lançamentos."
        >
          {canGo(other - year) && (
            <button type="button" className="solid-button" onClick={() => go(other - year)}>
              Ver {other}
            </button>
          )}
        </EmptyPage>
      </div>
    );
  }

  const before = { label: `Veio de ${year - 1}`, value: overview.carried };
  const numbers: { label: string; value: string; color?: string }[] =
    time === "future"
      ? [{ ...before, label: `Deve vir de ${year - 1}` }]
      : [
          before,
          { label: "Entrou", value: overview.received },
          { label: "Saiu", value: overview.spent, color: "var(--gastoT)" },
          { label: "Guardamos", value: overview.saved },
          {
            label: time === "current" ? "Temos hoje" : "Sobrou",
            value: overview.balance,
            color: "var(--apoio)",
          },
        ];

  return (
    <div className="page year-page">
      <Scene name="year/top" className="band year-top">
        {bar}
        <dl className="year-numbers arrive i1">
          {numbers.map(({ label, value, color }, i) => (
            <div key={label} style={{ "--p": color } as CSSProperties}>
              <dt>{label}</dt>
              <dd>
                <MoneyText value={value} run={1000} delay={i * 90} />
              </dd>
            </div>
          ))}
        </dl>
        {time !== "future" && <GoodToKnow overview={overview} />}
      </Scene>
      <Groups groups={overview.groups} time={time} />
      <Scene name="year/months" className="section year-months">
        <header className="arrive">
          <h2>Mês a mês</h2>
          <button
            type="button"
            className="text-button"
            aria-expanded={table}
            onClick={() => setTable(!table)}
          >
            {table ? "Ver em caixinhas" : "Ver em tabela"}
          </button>
        </header>
        {table ? (
          <MonthTable overview={overview} time={time} />
        ) : (
          <MonthTiles key={year} overview={overview} time={time} />
        )}
      </Scene>
      {overview.categories.length > 0 && <CategoryTiles categories={overview.categories} />}
      {overview.upcoming.length > 0 && <NextMonths months={overview.upcoming} />}
      <Timeline overview={overview} time={time} curved={overview.upcoming.length === 0} />
    </div>
  );
}

const fullDay = (date: string) =>
  `${Number(date.slice(8))} de ${nameOfMonth(date.slice(0, 7))}`;
