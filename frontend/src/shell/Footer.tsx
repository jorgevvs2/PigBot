import { Link } from "react-router";
import { PAGES, pathOf } from "../routes";
import { Logo } from "./Logo";

export function Footer({ month }: { month: string }) {
  return (
    <footer className="site-footer">
      <div>
        <Logo month={month} wait={520} />
        <p className="slogan">O porquinho que cuida do dinheiro da casa.</p>
      </div>
      <nav aria-label="Páginas, no rodapé">
        <span className="label">Páginas</span>
        <ul>
          {PAGES.map(({ path, name }) => (
            <li key={path}>
              <Link to={pathOf(month, path)}>{name}</Link>
            </li>
          ))}
        </ul>
      </nav>
      <div>
        <span className="label">Design</span>
        <b>Sâmylla Mariano da Silva</b>
        <a className="external" href="https://samylladesign.com">
          samylladesign.com
        </a>
      </div>
      <div>
        <span className="label">Desenvolvimento</span>
        <b>Jorge Vinicius Santos Castro</b>
        <a className="external" href="https://github.com/jorgevvs2">
          github.com/jorgevvs2
        </a>
      </div>
      <p className="rights">
        <span>
          © 2027 Sâmylla Mariano da Silva e Jorge Vinicius Santos Castro. Todos os direitos
          reservados.
        </span>
        <span>Feito no Brasil, com apoio de inteligência artificial.</span>
      </p>
    </footer>
  );
}
