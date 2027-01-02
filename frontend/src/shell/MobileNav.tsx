import { Link } from "react-router";
import { PAGES, pathOf, type Page } from "../routes";
import { Icon } from "../ui/Icon";

export function MobileNav({ month, page }: { month: string; page: Page }) {
  return (
    <nav className="mobile-nav" aria-label="Páginas">
      {PAGES.map(({ path, name, shortName, icon, activeIcon }) => (
        <Link
          key={path}
          to={pathOf(month, path)}
          aria-current={path === page ? "page" : undefined}
        >
          <i>
            <Icon name={path === page ? (activeIcon ?? icon) : icon} />
          </i>
          {shortName ?? name}
        </Link>
      ))}
    </nav>
  );
}
