import type { UseQueryResult } from "@tanstack/react-query";
import { useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { Navigate, Route, Routes, useLocation, useNavigationType, useParams } from "react-router";
import {
  useGet,
  type ApiError,
  type Card,
  type Entry,
  type Goals as GoalsData,
  type MonthData,
  type User,
  type YearOverview,
} from "./api";
import { CheckBurst } from "./components/CheckBurst";
import { Loading } from "./components/Loading";
import { Splash } from "./components/Splash";
import { DEMO, REPOSITORY } from "./demo";
import { currentMonth } from "./format";
import { isBrandNew } from "./empty";
import { useArrivals } from "./motion";
import { CardsPage } from "./pages/cards/CardsPage";
import { GoalsPage } from "./pages/goals/GoalsPage";
import { BrandNewHome } from "./pages/home/BrandNewHome";
import { HomePage } from "./pages/home/HomePage";
import { LedgerPage } from "./pages/ledger/LedgerPage";
import { LoginPage } from "./pages/LoginPage";
import { YearPage } from "./pages/year/YearPage";
import { ExportPanel } from "./panels/ExportPanel";
import { ImportPanel } from "./panels/ImportPanel";
import { PanelHost } from "./panels/PanelHost";
import { SignOutPanel } from "./panels/SignOutPanel";
import { isShownMonth, monthOf, newAddressOf, pageOf, pathOf } from "./routes";
import { BackToTop } from "./shell/BackToTop";
import { Footer } from "./shell/Footer";
import { Header } from "./shell/Header";
import { MobileNav } from "./shell/MobileNav";
import type { MoreItem } from "./shell/MoreMenu";
import { LoadError, OldDataNotice } from "./ui/LoadError";
import { Toast } from "./ui/Toast";

export function App() {
  const user = useGet<User>("me");

  // A lost connection does not take the person out of the site.
  if (user.data && user.error?.status !== 401) return <Site />;
  if (user.error?.status === 401) return <LoginPage />;
  if (user.error) return <LoadError error={user.error} onRetry={() => void user.refetch()} />;
  return (
    <div className="legacy legacy-screen">
      <Loading />
    </div>
  );
}

function Site() {
  const [panel, setPanel] = useState<"import" | "export" | "signout" | null>(null);
  const closePanel = () => setPanel(null);
  const main = useRef<HTMLElement>(null);
  const { pathname, search } = useLocation();
  const navigation = useNavigationType();
  const page = pageOf(pathname) ?? "";
  const month = monthOf(pathname, search);
  useArrivals(main);

  const shown = useRef(page);
  useLayoutEffect(() => {
    // When going back, the browser restores the place.
    if (shown.current !== page && navigation !== "POP") scrollTo(0, 0);
    shown.current = page;
  }, [page, navigation]);

  const more: MoreItem[] = [
    {
      icon: "importar",
      label: "Importar",
      detail: "Trazer as contas de um arquivo",
      onSelect: () => setPanel("import"),
    },
    {
      icon: "exportar",
      label: "Exportar",
      detail: "Baixar uma cópia das contas",
      onSelect: () => setPanel("export"),
    },
  ];
  // The demo has no sign-in to go back to.
  if (!DEMO) {
    more.push({
      icon: "sair",
      label: "Sair",
      detail: "Voltar para a tela de entrada",
      onSelect: () => setPanel("signout"),
    });
  }

  return (
    <PanelHost>
      <Header month={month} page={page} more={more} />
      {DEMO && (
        <p className="demo-strip">
          Demonstração com dados fictícios. <a href={REPOSITORY}>Ver o projeto no GitHub</a>
        </p>
      )}
      <main ref={main} tabIndex={-1}>
        <Routes>
          <Route path="/mes/:month" element={<MonthPage page="" />} />
          <Route path="/mes/:month/movimentacoes" element={<MonthPage page="movimentacoes" />} />
          <Route path="/mes/:month/:section" element={<OldAddress />} />
          <Route path="/cartoes/:card?" element={<Cards month={month} />} />
          <Route path="/metas" element={<Goals />} />
          <Route path="/ano" element={<Year month={month} />} />
          <Route path="*" element={<Navigate to={pathOf(currentMonth(), "")} replace />} />
        </Routes>
      </main>
      <Footer month={month} />
      <MobileNav month={month} page={page} />
      <BackToTop />
      {panel === "import" && <ImportPanel onClose={closePanel} />}
      {panel === "export" && <ExportPanel onClose={closePanel} />}
      {panel === "signout" && <SignOutPanel onClose={closePanel} />}
      <Toast />
      <div className="legacy">
        <CheckBurst />
        <Splash />
      </div>
    </PanelHost>
  );
}

/** A page with the month in its address. A wrong month goes to the current one. */
function MonthPage({ page }: { page: "" | "movimentacoes" }) {
  const { month = "" } = useParams();
  if (!isShownMonth(month)) return <Navigate to={pathOf(currentMonth(), page)} replace />;
  return page === "" ? <Home month={month} /> : <Ledger month={month} />;
}

/** What every page of a month needs. While another month loads, the one before stays. */
function useMonth(month: string) {
  const data = useGet<MonthData>(`months/${month}`);
  const cards = useGet<Card[]>("cards");
  return { data, cards, queries: [data, cards] };
}

type Query = UseQueryResult<unknown, ApiError>;

/** The page, once everything it needs arrived. Without that, never a zero in its place. */
function Loaded({ queries, children }: { queries: Query[]; children: () => ReactNode }) {
  const failed = queries.filter((query) => query.error);
  const retry = () => failed.forEach((query) => void query.refetch());
  if (queries.every((query) => query.data !== undefined)) {
    return (
      <>
        {failed.length > 0 && <OldDataNotice onRetry={retry} />}
        {children()}
      </>
    );
  }
  if (failed.length) return <LoadError error={failed[0]!.error} onRetry={retry} />;
  return (
    <div className="legacy">
      <Loading />
    </div>
  );
}

function Home({ month }: { month: string }) {
  const { data, cards, queries } = useMonth(month);
  const now = useGet<MonthData>(`months/${currentMonth()}`);
  return (
    <Loaded queries={[...queries, now]}>
      {() => {
        const page = (
          <HomePage
            month={data.data!.money.month}
            data={data.data!}
            now={now.data!}
            cards={cards.data!}
          />
        );
        if (cards.data!.length || now.data!.vale) return page;
        return (
          <MaybeBrandNew month={month} now={now.data!} cards={cards.data!}>
            {page}
          </MaybeBrandNew>
        );
      }}
    </Loaded>
  );
}

interface MaybeBrandNewProps {
  month: string;
  now: MonthData;
  cards: Card[];
  children: ReactNode;
}

/** Only without cards it is worth fetching every entry to find out. */
function MaybeBrandNew({ month, now, cards, children }: MaybeBrandNewProps) {
  const entries = useGet<Entry[]>("entries");
  return (
    <Loaded queries={[entries]}>
      {() =>
        isBrandNew(now, entries.data!, cards) ? (
          <BrandNewHome month={month} data={now} />
        ) : (
          children
        )
      }
    </Loaded>
  );
}

function Ledger({ month }: { month: string }) {
  const { data, cards, queries } = useMonth(month);
  return (
    <Loaded queries={queries}>
      {() => (
        <LedgerPage month={data.data!.money.month} data={data.data!} cards={cards.data!} />
      )}
    </Loaded>
  );
}

function Cards({ month }: { month: string }) {
  const { card } = useParams();
  const { data, cards, queries } = useMonth(month);
  return (
    <Loaded queries={queries}>
      {() => (
        <CardsPage
          month={data.data!.money.month}
          data={data.data!}
          cards={cards.data!}
          open={card}
        />
      )}
    </Loaded>
  );
}

/** Savings are about now, whatever month the other pages show. */
function Goals() {
  const { data, cards, queries } = useMonth(currentMonth());
  const goals = useGet<GoalsData>(`goals?month=${currentMonth()}`);
  return (
    <Loaded queries={[...queries, goals]}>
      {() => <GoalsPage goals={goals.data!} now={data.data!} cards={cards.data!} />}
    </Loaded>
  );
}

function Year({ month }: { month: string }) {
  const overview = useGet<YearOverview>(`years/${month.slice(0, 4)}/overview`);
  return (
    <Loaded queries={[overview]}>
      {() => <YearPage month={month} overview={overview.data!} />}
    </Loaded>
  );
}

function OldAddress() {
  const { month = "", section = "" } = useParams();
  const { search } = useLocation();
  return <Navigate to={newAddressOf(month, section, search)} replace />;
}
