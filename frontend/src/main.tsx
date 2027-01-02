import "@fontsource-variable/dm-sans";
import "@fontsource-variable/nunito";
import "./styles.css";
import "./styles/fonts.css";
import "./styles/tokens.css";
import "./styles/base.css";
import "./styles/parts.css";
import "./styles/pieces.css";
import "./styles/panels.css";
import "./styles/pigbot.css";
import "./styles/cards.css";
import "./styles/home.css";
import "./styles/ledger.css";
import "./styles/goals.css";
import "./styles/year.css";
import "./styles/empty.css";
import "./shell/shell.css";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, HashRouter } from "react-router";
import { ApiError } from "./api";
import { App } from "./App";
import { DEMO } from "./demo";
import { restoreMotion } from "./motion";
import { startTheme } from "./theme";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 10_000,
      retry: (count, error) => !(error instanceof ApiError && error.status >= 400) && count < 2,
    },
  },
});

restoreMotion();
startTheme();

// GitHub Pages only serves files, so the routes of the demo stay after the "#".
const Router = DEMO ? HashRouter : BrowserRouter;

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <Router>
        <App />
      </Router>
    </QueryClientProvider>
  </StrictMode>,
);
