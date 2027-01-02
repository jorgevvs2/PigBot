import type { CSSProperties } from "react";
import type { Spending } from "../../api";
import { formatReais } from "../../format";
import { compareMoney } from "../../money-input";
import { Scene } from "../../motion/Scene";
import { useOpenPanel } from "../../panels/PanelHost";
import { lookOf, MAIN_CATEGORIES } from "../../ui/categories";
import { CategoryIcon } from "../../ui/CategoryIcon";
import { MoneyText } from "../../ui/MoneyText";
import { SpendingDonut } from "./SpendingDonut";

/** Educação and Outras only appear when they have something to say. */
export const shownSpending = (rows: Spending[]): Spending[] =>
  rows.filter(
    ({ category, spent, limit }) =>
      MAIN_CATEGORIES.includes(category) || limit !== null || compareMoney(spent, "0.00") > 0,
  );

interface Props {
  month: string;
  rows: Spending[];
  spent: string;
  chosen: string;
  onChoose: (category: string) => void;
}

export function SpendingSection({ month, rows, spent, chosen, onChoose }: Props) {
  const openPanel = useOpenPanel();
  const openLimits = () => openPanel({ panel: "limits", month });
  const current = rows.find(({ category }) => category === chosen);
  const percent = Number(spent) > 0 ? (Number(current?.spent ?? 0) / Number(spent)) * 100 : 0;

  return (
    <Scene name="home/spending" className="section spending-section">
      <header className="arrive">
        <h2>Para onde o dinheiro vai</h2>
        <button type="button" className="outline-button tap" onClick={openLimits}>
          Definir limites
        </button>
      </header>
      <div className="spending">
        <div className="donut arrive i1">
          <SpendingDonut rows={rows} chosen={chosen} onChoose={onChoose} />
          <div key={chosen} className="donut-center changed2">
            <b>{chosen}</b>
            <strong>{Math.round(percent)}%</strong>
            <small>dos gastos</small>
          </div>
        </div>
        <div className="spending-list">
          {rows.map((row, index) => (
            <SpendingRow
              key={row.category}
              row={row}
              index={index}
              chosen={row.category === chosen}
              onChoose={() => onChoose(row.category)}
            />
          ))}
        </div>
      </div>
      <button type="button" className="outline-button phone-only arrive" onClick={openLimits}>
        Definir limites
      </button>
    </Scene>
  );
}

const METERS = [300, 260, 240, 240, 180, 180, 180, 180];

interface RowProps {
  row: Spending;
  index: number;
  chosen: boolean;
  onChoose: () => void;
}

function SpendingRow({ row, index, chosen, onChoose }: RowProps) {
  const { category, spent, limit, remaining } = row;
  const over = remaining?.startsWith("-") ?? false;
  const left = formatReais((remaining ?? "0.00").replace("-", ""));
  const name = index < 4 ? 24 : 18;
  const amount = index === 0 ? 44 : index < 4 ? 28 : 24;
  const style = {
    "--i": index + 1,
    "--n": `calc(max(17px, ${name} * var(--u)))`,
    "--sn": (40 / name).toFixed(2),
    "--m": `calc(max(${index ? 18 : 22}px, ${amount} * var(--u)))`,
    "--sm": (72 / amount).toFixed(2),
    "--lw": `${METERS[index]}px`,
    "--p": limit ? Math.min(100, (Number(spent) / Number(limit)) * 100) : 0,
  } as CSSProperties;
  const classes = ["spending-row arrive", `cat-${lookOf(category).color}`, over && "over"];

  return (
    <button
      type="button"
      className={[...classes, chosen && "chosen"].filter(Boolean).join(" ")}
      style={style}
      aria-pressed={chosen}
      onClick={onChoose}
      onPointerEnter={(event) => {
        // On wide screens the rows keep their size, so the mouse can choose.
        if (event.pointerType === "mouse" && innerWidth >= 820) onChoose();
      }}
      onFocus={(event) => event.currentTarget.matches(":focus-visible") && onChoose()}
    >
      <CategoryIcon category={category} />
      <span>
        <b>{category}</b>
        <span className="meter">
          <i />
        </span>
        <small>
          {limit === null ? (
            "Sem limite"
          ) : over ? (
            <>
              <span className="wide">
                Passou {left} do limite de {formatReais(limit)}
              </span>
              <span className="narrow">Passou {left}</span>
            </>
          ) : (
            <>
              <span className="wide">
                Limite {formatReais(limit)}, ainda cabem {left}
              </span>
              <span className="narrow">Cabem {left}</span>
            </>
          )}
        </small>
      </span>
      <strong>
        <MoneyText value={spent} run={700} />
      </strong>
    </button>
  );
}
