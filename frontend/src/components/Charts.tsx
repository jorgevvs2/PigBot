import type { CategoryTotal, YearMonth } from "../api";
import { formatMoney, nameOfMonth, sumMoney } from "../format";
import { useCentered } from "../motion";

const COLORS = ["#457b61", "#eaa0b7", "#b2cb21", "#dc987a", "#7d9d75", "#934758", "#ebcb73"];
const REST_COLOR = "#9fabb6";

export function Donut({ categories, total }: { categories: CategoryTotal[]; total: string }) {
  const used = categories.filter((c) => Number(c.spent) > 0);
  const rest = used.slice(COLORS.length);
  const slices = used
    .slice(0, COLORS.length)
    .map((c, i) => ({ name: c.category, value: c.spent, color: COLORS[i]! }));
  if (rest.length > 0) {
    const value = sumMoney(rest.map((c) => c.spent));
    slices.push({ name: `Mais ${rest.length}`, value, color: REST_COLOR });
  }

  let end = 0;
  const stops = slices.map(({ value, color }) => {
    const start = end;
    end += (Number(value) / Number(total)) * 100;
    return `${color} ${start}% ${end}%`;
  });
  return (
    <div className="donut-layout">
      <div
        className="donut"
        style={stops.length > 0 ? { background: `conic-gradient(${stops.join(",")})` } : undefined}
      >
        <p>
          Total previsto
          <strong>{formatMoney(total)}</strong>
        </p>
      </div>
      {slices.length === 0 ? (
        <p className="hint">Nenhuma despesa neste mês.</p>
      ) : (
        <dl className="legend">
          {slices.map(({ name, value, color }) => (
            <div key={name}>
              <dt>
                <i style={{ background: color }} />
                {name}
              </dt>
              <dd>{formatMoney(value)}</dd>
            </div>
          ))}
        </dl>
      )}
    </div>
  );
}

interface YearChartProps {
  months: YearMonth[];
  /** Month on screen, kept in view when the chart does not fit. */
  month: string;
  show: "balance" | "installments";
}

export function YearChart({ months, month: current, show }: YearChartProps) {
  const scroll = useCentered<HTMLDivElement>("[data-current]", current);
  const bars = months.map((m) => {
    const balance = Number(m.forecast_balance);
    return show === "balance"
      ? {
          month: m.month,
          title: `Entradas ${formatMoney(m.income)}, saldo ${formatMoney(m.forecast_balance)}`,
          values: [
            { size: Number(m.income), className: "bar-income" },
            { size: Math.abs(balance), className: balance < 0 ? "bar-negative" : "bar-balance" },
          ],
        }
      : {
          month: m.month,
          title: `Parcelas ${formatMoney(m.installments)}`,
          values: [{ size: Number(m.installments), className: "bar-installments" }],
        };
  });
  const largest = Math.max(1, ...bars.flatMap((b) => b.values.map((v) => v.size)));
  const legend =
    show === "balance"
      ? [
          ["bar-income", "Entradas previstas"],
          ["bar-balance", "Saldo previsto"],
          ["bar-negative", "Saldo negativo"],
        ]
      : [["bar-installments", "Parcelas da família"]];

  return (
    <>
      <div ref={scroll} className="chart-scroll">
        <ul className="chart">
          {bars.map(({ month, title, values }) => (
            <li
              key={month}
              data-current={month === current || undefined}
              title={`${nameOfMonth(month)}: ${title}`}>
              <span className="visually-hidden">{`${nameOfMonth(month)}: ${title}`}</span>
              <div className="bars" aria-hidden="true">
                {values.map(({ size, className }) => (
                  <i
                    key={className}
                    className={className}
                    style={{ height: `${(size / largest) * 100}%` }}
                  />
                ))}
              </div>
              <span aria-hidden="true">{nameOfMonth(month).slice(0, 3)}</span>
            </li>
          ))}
        </ul>
      </div>
      <p className="chart-legend">
        {legend.map(([className, name]) => (
          <span key={name}>
            <i className={className} />
            {name}
          </span>
        ))}
      </p>
    </>
  );
}
