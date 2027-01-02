import { useQueryClient, type UseQueryResult } from "@tanstack/react-query";
import { useLayoutEffect, useRef } from "react";
import { Navigate, Route, Routes, useLocation, useNavigationType, useParams } from "react-router";
import {
  request,
  useGet,
  type ApiError,
  type Card,
  type Goals as GoalsData,
  type MonthData,
  type User,
  type YearOverview,
} from "./api";
import { useBackupActions } from "./components/BackupActions";
import { CheckBurst } from "./components/CheckBurst";
import { LoadError } from "./components/LoadError";
import { Loading } from "./components/Loading";
import { Splash } from "./components/Splash";
import { Toast } from "./components/Toast";
import { DEMO, REPOSITORY } from "./demo";
import { currentMonth } from "./format";
import { useArrivals } from "./motion";
import { CardsPage } from "./pages/cards/CardsPage";
import { GoalsPage } from "./pages/goals/GoalsPage";
import { HomePage } from "./pages/home/HomePage";
import { LedgerPage } from "./pages/ledger/LedgerPage";
import { LoginPage } from "./pages/LoginPage";
import { YearPage } from "./pages/year/YearPage";
import { PanelHost } from "./panels/PanelHost";
import { isShownMonth, monthOf, newAddressOf, pageOf, pathOf } from "./routes";
import { BackToTop } from "./shell/BackToTop";
import { Footer } from "./shell/Footer";
import { Header } from "./shell/Header";
import { MobileNav } from "./shell/MobileNav";
import type { MoreItem } from "./shell/MoreMenu";

export function App() {
  const user = useGet<User>("me");

  if (user.data && !user.error) return <Site />;
  return (
    <div className="legacy legacy-screen">
      {user.error?.status === 401 ? (
        <LoginPage />
      ) : user.error ? (
        <LoadError query={user} />
      ) : (
        <Loading />
      )}
    </div>
  );
}

function Site() {
  const client = useQueryClient();
  const backup = useBackupActions();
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

  async function logout() {
    await request("POST", "logout");
    client.clear();
    window.location.assign("/");
  }

  const more: MoreItem[] = [
    {
      icon: "importar",
      label: "Importar",
      detail: "Trazer lançamentos de um arquivo",
      onSelect: backup.chooseFile,
    },
    {
      icon: "exportar",
      label: "Exportar",
      detail: "Baixar uma cópia das contas",
      onSelect: backup.save,
    },
  ];
  // The demo has no sign-in to go back to.
  if (!DEMO) {
    more.push({
      icon: "sair",
      label: "Sair",
      detail: "Voltar para a tela de entrada",
      onSelect: logout,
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
      <div className="legacy">
        {backup.parts}
        <CheckBurst />
        <Toast />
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

function Waiting({ queries }: { queries: UseQueryResult<unknown, ApiError>[] }) {
  const failed = queries.find((query) => query.error);
  return <div className="legacy">{failed ? <LoadError query={failed} /> : <Loading />}</div>;
}

const isReady = (queries: UseQueryResult<unknown, ApiError>[]) =>
  queries.every((query) => query.data && !query.error);

function Home({ month }: { month: string }) {
  const { data, cards, queries } = useMonth(month);
  const now = useGet<MonthData>(`months/${currentMonth()}`);
  if (!isReady([...queries, now])) return <Waiting queries={[...queries, now]} />;
  return (
    <HomePage
      month={data.data!.money.month}
      data={data.data!}
      now={now.data!}
      cards={cards.data!}
    />
  );
}

function Ledger({ month }: { month: string }) {
  const { data, cards, queries } = useMonth(month);
  if (!isReady(queries)) return <Waiting queries={queries} />;
  return <LedgerPage month={data.data!.money.month} data={data.data!} cards={cards.data!} />;
}

function Cards({ month }: { month: string }) {
  const { card } = useParams();
  const { data, cards, queries } = useMonth(month);
  if (!isReady(queries)) return <Waiting queries={queries} />;
  return (
    <CardsPage
      month={data.data!.money.month}
      data={data.data!}
      cards={cards.data!}
      open={card}
    />
  );
}

/** Savings are about now, whatever month the other pages show. */
function Goals() {
  const { data, cards, queries } = useMonth(currentMonth());
  const goals = useGet<GoalsData>(`goals?month=${currentMonth()}`);
  if (!isReady([...queries, goals])) return <Waiting queries={[...queries, goals]} />;
  return <GoalsPage goals={goals.data!} now={data.data!} cards={cards.data!} />;
}

function Year({ month }: { month: string }) {
  const overview = useGet<YearOverview>(`years/${month.slice(0, 4)}/overview`);
  if (!isReady([overview])) return <Waiting queries={[overview]} />;
  return <YearPage month={month} overview={overview.data!} />;
}

function OldAddress() {
  const { month = "", section = "" } = useParams();
  const { search } = useLocation();
  return <Navigate to={newAddressOf(month, section, search)} replace />;
}
