import { useNavigate } from "react-router";
import { addMonths, monthAndYear } from "../format";
import { isShownMonth } from "../routes";

interface Props {
  month: string;
  /** Where the page is in another month. */
  pathIn: (month: string) => string;
}

export const capital = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

export function MonthBar({ month, pathIn }: Props) {
  const navigate = useNavigate();
  const step = (count: number, label: string, arrow: string) => (
    <button
      type="button"
      className="tap"
      aria-label={label}
      disabled={!isShownMonth(addMonths(month, count))}
      onClick={() => navigate(pathIn(addMonths(month, count)))}
    >
      {arrow}
    </button>
  );
  return (
    <div className="month-bar arrive">
      {step(-1, "Mês anterior", "‹")}
      <span key={month} className="month-name" aria-live="polite">
        {capital(monthAndYear(month))}
      </span>
      {step(1, "Próximo mês", "›")}
    </div>
  );
}
