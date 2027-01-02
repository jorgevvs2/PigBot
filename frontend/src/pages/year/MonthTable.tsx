import type { MonthMoney, YearOverview } from "../../api";
import { formatReais } from "../../format";
import { monthName, type YearTime } from "./year-text";

const COLUMNS = [
  { key: "received", label: "Entrou" },
  { key: "fixed", label: "Fixos" },
  { key: "installments", label: "Parcelas" },
  { key: "single", label: "Gastos únicos", onlyDone: true },
  { key: "spent", label: "Saiu", className: "money-out" },
  { key: "saved", label: "Metas", onlyDone: true },
  { key: "balance", label: "Sobrou", className: "money-left", onlyDone: true },
] as const;

/** The column says it is money, so the cells only have the number. */
const plain = (value: string) => formatReais(value).replace("R$\u00a0", "");

const NOTES: Record<string, string> = { current: "até hoje", forecast: "previsto" };
const ROWS: Record<string, string> = { current: "now", forecast: "forecast" };

export function MonthTable({ overview, time }: { overview: YearOverview; time: YearTime }) {
  const cell = (month: MonthMoney, column: (typeof COLUMNS)[number]) =>
    (month.state === "forecast" && "onlyDone" in column) ||
    (column.key === "saved" && Number(month.saved) === 0)
      ? ""
      : plain(month[column.key]);
  return (
    <div className="box table-scroll" tabIndex={0} role="group" aria-label="Tabela dos meses">
      <table className="year-table">
        <thead>
          <tr>
            <th scope="col">Mês</th>
            {COLUMNS.map(({ key, label }) => (
              <th key={key} scope="col">
                {label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {overview.months.map((month) => (
            <tr key={month.month} className={ROWS[month.state]}>
              <td>
                {monthName(month.month)}
                {NOTES[month.state] && <em>{NOTES[month.state]}</em>}
              </td>
              {COLUMNS.map((column) => (
                <td
                  key={column.key}
                  className={"className" in column ? column.className : undefined}
                >
                  {cell(month, column)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
        {time !== "future" && (
          <tfoot>
            <tr>
              <td>{time === "current" ? "Total até hoje" : "Total"}</td>
              {COLUMNS.map((column) => (
                <td
                  key={column.key}
                  className={"className" in column ? column.className : undefined}
                >
                  {plain(overview[column.key])}
                </td>
              ))}
            </tr>
          </tfoot>
        )}
      </table>
    </div>
  );
}
