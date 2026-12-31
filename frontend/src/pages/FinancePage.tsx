import { Link, Navigate, NavLink, useNavigate, useParams } from "react-router";
import { useGet, type MonthData } from "../api";
import { AddEntry } from "../components/AddEntry";
import { BackupActions } from "../components/BackupActions";
import { Hero } from "../components/Hero";
import { Icon } from "../components/Icon";
import { LoadError } from "../components/LoadError";
import { Loading } from "../components/Loading";
import { DEMO, DEMO_TODAY } from "../demo";
import { addMonths, currentMonth, nameOfMonth } from "../format";
import { useCentered } from "../motion";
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

export const TABS = [
  { path: "", icon: "home" as const, name: "Visão geral", Content: OverviewTab },
  { path: "lancamentos", icon: "list" as const, name: "Lançamentos", Content: LedgerTab },
  { path: "calendario", icon: "month" as const, name: "Calendário", Content: CalendarTab },
  { path: "cartoes", icon: "card" as const, name: "Cartões", Content: CardsTab },
  { path: "receitas", icon: "in" as const, name: "Receitas e Alelo", Content: IncomeTab },
  { path: "reembolsos", icon: "repeat" as const, name: "Reembolsos", Content: RefundsTab },
  { path: "metas", icon: "goal" as const, name: "Metas", Content: GoalsTab },
  { path: "investimentos", icon: "trend" as const, name: "Investimentos", Content: InvestmentsTab },
  { path: "ano", icon: "year" as const, name: "Resumo anual", Content: YearTab },
];
const YEARS = DEMO
  ? [Number(DEMO_TODAY.slice(0, 4))]
  : Array.from({ length: 36 }, (_, i) => 2020 + i);
/** The demo has a single year. */
const isShown = (month: string) => !DEMO || month.slice(0, 4) === DEMO_TODAY.slice(0, 4);
const MONTHS = Array.from({ length: 12 }, (_, i) => String(i + 1).padStart(2, "0"));

export function FinancePage() {
  const { month = "", section = "" } = useParams();
  const valid = /^20\d\d-(0[1-9]|1[0-2])$/.test(month) && isShown(month);
  const tab = TABS.find((t) => t.path === section);
  if (!valid || !tab) return <Navigate to={`/mes/${valid ? month : currentMonth()}`} replace />;
  return <Finance month={month} tab={tab} />;
}

function Finance({ month, tab }: { month: string; tab: (typeof TABS)[number] }) {
  const query = useGet<MonthData>(`months/${month}`);
  const navigate = useNavigate();
  // Changing the month keeps the open section.
  const pathOf = (value: string) => `/mes/${value}${tab.path && `/${tab.path}`}`;
  const year = Number(month.slice(0, 4));
  const { Content } = tab;
  const tabs = useCentered<HTMLElement>(".active", tab.path);

  return (
    <>
      <Hero
        eyebrow="Finanças do mês"
        title={`${nameOfMonth(month)} ${year}`}
        text="Organize o presente e planeje os próximos meses."
      >
        <AddEntry className="lime add" month={month} label="Novo lançamento" />
        <BackupActions />
      </Hero>

      <div className="period">
        {isShown(addMonths(month, -1)) && (
          <Link className="step" to={pathOf(addMonths(month, -1))} aria-label="Mês anterior">
            <Icon name="left" />
          </Link>
        )}
        <select
          aria-label="Mês"
          value={month.slice(5)}
          onChange={(e) => navigate(pathOf(`${year}-${e.target.value}`))}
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
          onChange={(e) => navigate(pathOf(`${e.target.value}-${month.slice(5)}`))}
        >
          {(YEARS.includes(year) ? YEARS : [year, ...YEARS]).map((y) => (
            <option key={y}>{y}</option>
          ))}
        </select>
        {isShown(addMonths(month, 1)) && (
          <Link className="step" to={pathOf(addMonths(month, 1))} aria-label="Próximo mês">
            <Icon name="right" />
          </Link>
        )}
        <Link className="text-link" to={pathOf(currentMonth())}>
          Hoje
        </Link>
      </div>

      <nav ref={tabs} className="tabs" aria-label="Seções financeiras">
        {TABS.map(({ path, name }) => (
          <NavLink key={path} end to={`/mes/${month}${path && `/${path}`}`}>
            {name}
          </NavLink>
        ))}
      </nav>

      {query.error ? (
        <LoadError query={query} />
      ) : !query.data ? (
        <Loading />
      ) : (
        // The key replays the entrance when the section changes, but not between months.
        <div key={tab.path} className={query.isPlaceholderData ? "tab-content stale" : "tab-content"}>
          <Content data={query.data} month={month} />
        </div>
      )}
    </>
  );
}
