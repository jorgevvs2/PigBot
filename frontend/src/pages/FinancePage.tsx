import { Link, useNavigate } from "react-router";
import { useGet, type MonthData } from "../api";
import { Hero } from "../components/Hero";
import { Icon } from "../components/Icon";
import { LoadError } from "../components/LoadError";
import { Loading } from "../components/Loading";
import { addMonths, currentMonth, nameOfMonth } from "../format";
import { useMotionToggle } from "../motion";
import { isShownMonth, pathOf, type Page } from "../routes";
import { CardsTab } from "./finance/CardsTab";
import { GoalsTab } from "./finance/GoalsTab";
import { InvestmentsTab } from "./finance/InvestmentsTab";
import { RefundsTab } from "./finance/RefundsTab";
import { YearTab } from "./finance/YearTab";

export interface TabProps {
  data: MonthData;
  month: string;
}

/** The old tabs that each page shows, one below the other, until the new page replaces them. */
const TABS = {
  "": [],
  movimentacoes: [],
  cartoes: [CardsTab, RefundsTab],
  metas: [GoalsTab, InvestmentsTab],
  ano: [YearTab],
};

const YEARS = Array.from({ length: 36 }, (_, i) => 2020 + i).filter((year) =>
  isShownMonth(`${year}-01`),
);
const MONTHS = Array.from({ length: 12 }, (_, i) => String(i + 1).padStart(2, "0"));

interface Props {
  page: Page;
  month: string;
}

export function FinancePage({ page, month }: Props) {
  const query = useGet<MonthData>(`months/${month}`);
  const navigate = useNavigate();
  const motion = useMotionToggle();
  const year = Number(month.slice(0, 4));

  const contents = TABS[page];

  const pathIn = (value: string) => pathOf(value, page);

  return (
    <div className="legacy legacy-screen">
      <div className="legacy-content">
        <Hero
          eyebrow="Finanças do mês"
          title={`${nameOfMonth(month)} ${year}`}
          text="Organize o presente e planeje os próximos meses."
        />

        <div className="period">
          {isShownMonth(addMonths(month, -1)) && (
            <Link className="step" to={pathIn(addMonths(month, -1))} aria-label="Mês anterior">
              <Icon name="left" />
            </Link>
          )}
          <select
            aria-label="Mês"
            value={month.slice(5)}
            onChange={(e) => navigate(pathIn(`${year}-${e.target.value}`))}
          >
            {MONTHS.map((m) => (
              <option key={m} value={m}>
                {nameOfMonth(`2026-${m}`)}
              </option>
            ))}
          </select>
          <select
            aria-label="Ano"
            value={year}
            onChange={(e) => navigate(pathIn(`${e.target.value}-${month.slice(5)}`))}
          >
            {(YEARS.includes(year) ? YEARS : [year, ...YEARS]).map((y) => (
              <option key={y}>{y}</option>
            ))}
          </select>
          {isShownMonth(addMonths(month, 1)) && (
            <Link className="step" to={pathIn(addMonths(month, 1))} aria-label="Próximo mês">
              <Icon name="right" />
            </Link>
          )}
          <Link className="text-link" to={pathIn(currentMonth())}>
            Hoje
          </Link>
          <button
            className="motion-toggle"
            onClick={motion.toggle}
            title={motion.on ? "Pausar animações" : "Ativar animações"}
            aria-label={motion.on ? "Pausar animações" : "Ativar animações"}
          >
            <Icon name={motion.on ? "pause" : "play"} />
          </button>
        </div>

        {query.error ? (
          <LoadError query={query} />
        ) : !query.data ? (
          <Loading />
        ) : (
          // The key replays the entrance when the page changes, but not between months.
          <div
            key={page}
            className={query.isPlaceholderData ? "tab-content stale" : "tab-content"}
          >
            {contents.map((Content, index) => (
              <Content key={index} data={query.data} month={month} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
