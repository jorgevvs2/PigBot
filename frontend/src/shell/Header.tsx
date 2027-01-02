import { useEffect, useState } from "react";
import { Link } from "react-router";
import { useOpenPanel } from "../panels/PanelHost";
import { PAGES, pathOf, type Page } from "../routes";
import { Logo } from "./Logo";
import { MoreMenu, MorePanel, type MoreItem } from "./MoreMenu";
import { ThemeToggle } from "./ThemeToggle";

interface Props {
  month: string;
  page: Page;
  more: MoreItem[];
}

export function Header({ month, page, more }: Props) {
  const openPanel = useOpenPanel();
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const update = () => setScrolled(scrollY > 24);
    update();
    addEventListener("scroll", update, { passive: true });
    return () => removeEventListener("scroll", update);
  }, []);

  return (
    <header className={scrolled ? "site-header scrolled" : "site-header"}>
      <Logo month={month} />
      <nav className="site-nav" aria-label="Páginas">
        {PAGES.map(({ path, name }) => (
          <Link
            key={path}
            className="tap"
            to={pathOf(month, path)}
            aria-current={path === page ? "page" : undefined}
          >
            {name}
          </Link>
        ))}
      </nav>
      <div className="header-actions">
        <MoreMenu items={more} />
        <ThemeToggle />
        <MorePanel items={more} />
        <button
          className="action-button new-entry"
          onClick={() => openPanel({ panel: "entry", month })}
        >
          + Novo<span>&nbsp;lançamento</span>
        </button>
      </div>
    </header>
  );
}
