import { Link, useNavigate, useSearchParams } from "react-router";
import { useGet, type MonthData } from "../api";
import { Hero } from "../components/Hero";
import { Icon } from "../components/Icon";
import { LoadError } from "../components/LoadError";
import { Loading } from "../components/Loading";
import { addMonths, currentMonth, nameOfMonth } from "../format";
import { useMotionToggle } from "../motion";
import { isShownMonth, pathOf, type Page } from "../routes";
import { CalendarTab } from "./finance/CalendarTab";
import { CardsTab } from "./finance/CardsTab";
import { GoalsTab } from "./finance/GoalsTab";
import { IncomeTab } from "./finance/IncomeTab";
import { InvestmentsTab } from "./finance/InvestmentsTab";
import { LedgerTab } from "./finance/LedgerTab";
import { OverviewTab } from "./finance/OverviewTab";
import { RefundsTab } from "./finance/RefundsTab";
import { YearTab } from "./finance/YearTab";

export interface TabProps {
  data: MonthData;
  month: string;
}

/** The old tabs that each page shows, one below the other, until the new page replaces them. */
const TABS = {
  "": [OverviewTab],
  cartoes: [CardsTab, RefundsTab],
  metas: [GoalsTab, InvestmentsTab],
  ano: [YearTab],
};

/** The parts of Movimentações, chosen with "?aba=". */
const PARTS = [
  { part: "calendario", name: "Calendário", Content: CalendarTab },
  { part: "lancamentos", name: "Lançamentos", Content: LedgerTab },
  { part: "receitas", name: "Receitas e Alelo", Content: IncomeTab },
];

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
  const [params] = useSearchParams();
  const year = Number(month.slice(0, 4));

  // A link with filters opens the list, which is the part that has them.
  const filtered = params.has("pagamento") || params.has("situacao");
  const chosen = params.get("aba") ?? (filtered ? "lancamentos" : "calendario");
  const open = page === "movimentacoes" ? (PARTS.find((p) => p.part === chosen) ?? PARTS[0]!) : null;
  const contents = page === "movimentacoes" ? [open!.Content] : TABS[page];

  const pathIn = (value: string, part = open?.part) =>
    pathOf(value, page, part ? new URLSearchParams({ aba: part }) : undefined);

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

        {open && (
          <nav className="tabs" aria-label="Partes de Movimentações">
            {PARTS.map(({ part, name }) => (
              <Link
                key={part}
                className={part === open.part ? "active" : undefined}
                aria-current={part === open.part ? "page" : undefined}
                to={pathIn(month, part)}
              >
                {name}
              </Link>
            ))}
          </nav>
        )}

        {query.error ? (
          <LoadError query={query} />
        ) : !query.data ? (
          <Loading />
        ) : (
          // The key replays the entrance when the page changes, but not between months.
          <div
            key={`${page}/${open?.part}`}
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
