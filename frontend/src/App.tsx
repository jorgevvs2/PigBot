import { useQueryClient } from "@tanstack/react-query";
import { useRef } from "react";
import { Link, Navigate, Route, Routes, useMatch } from "react-router";
import { request, useGet, type User } from "./api";
import { Spark } from "./components/Art";
import { CheckBurst } from "./components/CheckBurst";
import { Icon } from "./components/Icon";
import { LoadError } from "./components/LoadError";
import { Loading } from "./components/Loading";
import { Splash } from "./components/Splash";
import { Toast } from "./components/Toast";
import { DEMO, REPOSITORY } from "./demo";
import { currentMonth } from "./format";
import { useArrivals, useMotionToggle } from "./motion";
import { FinancePage, TABS } from "./pages/FinancePage";
import { LoginPage } from "./pages/LoginPage";

export function App() {
  const user = useGet<User>("me");

  if (user.error?.status === 401) return <LoginPage />;
  if (user.error) return <LoadError query={user} />;
  if (!user.data) return <Loading />;
  return <Site user={user.data} />;
}

function Site({ user }: { user: User }) {
  const client = useQueryClient();
  const motion = useMotionToggle();
  const main = useRef<HTMLElement>(null);
  useArrivals(main);
  // The menu keeps the month being viewed.
  const open = useMatch("/mes/:month/:section?")?.params;
  const month = open?.month ?? currentMonth();
  const section = open?.section ?? "";

  async function logout() {
    await request("POST", "logout");
    client.clear();
    window.location.assign("/");
  }

  return (
    <div className="shell">
      <header className="sidebar">
        <span className="wordmark">
          Pig Bot
          <Spark />
        </span>
        <nav aria-label="Principal">
          {TABS.map(({ path, name, icon }) => (
            <Link
              key={path}
              className={path === section ? "active" : undefined}
              aria-current={path === section ? "page" : undefined}
              to={`/mes/${month}${path && `/${path}`}`}
            >
              <Icon name={icon} />
              {name}
            </Link>
          ))}
        </nav>
        <div className="account">
          <span className="avatar" aria-hidden="true">
            {user.display_name.charAt(0).toUpperCase()}
          </span>
          <span className="account-name">{user.display_name}</span>
          <button
            className="motion-toggle"
            onClick={motion.toggle}
            title={motion.on ? "Pausar animações" : "Ativar animações"}
            aria-label={motion.on ? "Pausar animações" : "Ativar animações"}
          >
            <Icon name={motion.on ? "pause" : "play"} />
          </button>
          {!DEMO && (
            <button className="link" onClick={logout}>
              Sair
            </button>
          )}
        </div>
      </header>
      <main ref={main}>
        {DEMO && (
          <p className="demo-notice">
            Demonstração com dados fictícios. <a href={REPOSITORY}>Ver o projeto no GitHub</a>
          </p>
        )}
        <div className="page">
          <Routes>
            <Route path="/mes/:month/:section?" element={<FinancePage />} />
            <Route path="*" element={<Navigate to={`/mes/${currentMonth()}`} replace />} />
          </Routes>
        </div>
      </main>
      <CheckBurst />
      <Toast />
      <Splash />
    </div>
  );
}
