import { useState, type CSSProperties } from "react";
import type { MonthMoney, YearOverview } from "../../api";
import { addMonths, formatReais, nameOfMonth } from "../../format";
import { negate } from "../../money-input";
import { monthName, type YearTime } from "./year-text";

const isForecast = (month: MonthMoney) => month.state === "forecast";
const isCurrent = (month: MonthMoney) => month.state === "current";

interface Props {
  overview: YearOverview;
  time: YearTime;
}

export function MonthTiles({ overview, time }: Props) {
  const { months, today } = overview;
  const [chosen, setChosen] = useState(
    () => months.find(isCurrent)?.month ?? months.at(time === "past" ? -1 : 0)!.month,
  );
  const open = months.find(({ month }) => month === chosen) ?? months[0]!;
  return (
    <div className="month-by-month">
      <div className="tiles">
        {months.map((month, i) => (
          <button
            key={month.month}
            type="button"
            className={`box tile arrive${isForecast(month) ? " forecast" : ""}`}
            style={{ "--i": i * 0.5 + 1 } as CSSProperties}
            aria-pressed={month === open}
            onClick={() => setChosen(month.month)}
          >
            <span>{monthName(month.month)}</span>
            <b>{formatReais(month.spent)}</b>
            <small>{underTile(month)}</small>
          </button>
        ))}
      </div>
      <OneMonth month={open} today={today} />
    </div>
  );
}

function underTile(month: MonthMoney): string {
  if (isForecast(month)) return "já comprometido";
  if (isCurrent(month)) return "até hoje";
  return Number(month.balance) < 0
    ? `faltou ${formatReais(negate(month.balance))}`
    : `sobrou ${formatReais(month.balance)}`;
}

function OneMonth({ month, today }: { month: MonthMoney; today: string }) {
  const forecast = isForecast(month);
  const rows = [
    // What is left to spend only counts on the salaries.
    { label: "Entrou", value: month.received, hidden: forecast },
    { label: "Salários", value: month.salary, hidden: !forecast },
    { label: "Fixos", value: negate(month.fixed) },
    { label: "Parcelas", value: negate(month.installments) },
    { label: "Gastos únicos", value: negate(month.single), hidden: forecast },
    { label: "Guardamos em metas", value: negate(month.saved), hidden: forecast },
  ].filter(({ value, hidden }) => !hidden && Number(value) !== 0);
  const before = nameOfMonth(addMonths(month.month, -1));
  const carried = Number(month.carried);
  return (
    <div className="box one-month arrive" style={{ "--i": 4 } as CSSProperties} aria-live="polite">
      <h3>{monthName(month.month)}</h3>
      <p className="support">
        {forecast
          ? "Previsão, só com o que já está certo"
          : isCurrent(month)
            ? `Até hoje, dia ${Number(today.slice(8))}`
            : "Mês fechado"}
      </p>
      <dl key={month.month}>
        {rows.map(({ label, value }, i) => (
          <div key={label} style={{ "--i": i } as CSSProperties}>
            <dt>{label}</dt>
            <dd>{formatReais(value)}</dd>
          </div>
        ))}
        <div className="total" style={{ "--i": 5 } as CSSProperties}>
          <dt>
            {forecast
              ? "Vai sobrar para gastar"
              : isCurrent(month)
                ? "Temos hoje"
                : Number(month.balance) < 0
                  ? "Faltou"
                  : "Sobrou"}
          </dt>
          <dd>{formatReais(month.free ?? month.balance)}</dd>
        </div>
      </dl>
      {!forecast && carried !== 0 && (
        <small className="support">
          {carried > 0
            ? `Já conta com ${formatReais(month.carried)} que vieram de ${before}.`
            : `Já desconta ${formatReais(negate(month.carried))} que faltaram em ${before}.`}
        </small>
      )}
    </div>
  );
}
