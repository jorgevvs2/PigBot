import { useState, type CSSProperties } from "react";
import type { MonthAmount } from "../../api";
import { nameOfMonth, sumMoney } from "../../format";
import { capital } from "../../ui/MonthBar";
import { MoneyText } from "../../ui/MoneyText";

const AT_FIRST = 6;

export function UpcomingInstallments({ months, now }: { months: MonthAmount[]; now: string }) {
  const [all, setAll] = useState(false);
  const shown = all ? months : months.slice(0, AT_FIRST);
  const most = Math.max(...months.map(({ amount }) => Number(amount)), 1);
  // The year only matters when the same month may appear twice.
  const long = months.length > 12;
  return (
    <div className="board arrive">
      <header>
        <div>
          <h3>Parcelas que ainda vêm</h3>
          <span className="support">
            {months.length ? "Já saem do dinheiro do mês" : `Nenhuma depois de ${nameOfMonth(now)}`}
          </span>
        </div>
        {months.length > 0 && (
          <div>
            <span className="support">Somam</span>
            <strong>
              <MoneyText value={sumMoney(months.map(({ amount }) => amount))} />
            </strong>
          </div>
        )}
      </header>
      {shown.map(({ month, amount }, index) => (
        <div
          key={month}
          className="installment"
          style={{ "--i": Math.min(index, 8), "--h": Number(amount) / most } as CSSProperties}
        >
          <span>
            {capital(nameOfMonth(month))}
            {long && ` ${month.slice(2, 4)}`}
          </span>
          <span className="installment-track">
            <i />
          </span>
          <b>
            <MoneyText value={amount} />
          </b>
        </div>
      ))}
      {shown.length < months.length && (
        <button type="button" className="text-button" onClick={() => setAll(true)}>
          Ver os {months.length} meses
        </button>
      )}
    </div>
  );
}
