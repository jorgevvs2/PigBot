import type { CSSProperties } from "react";
import type { YearOverview } from "../../api";
import { formatReais } from "../../format";
import { negate } from "../../money-input";
import { Scene } from "../../motion/Scene";
import { MoneyText } from "../../ui/MoneyText";
import { monthName } from "./year-text";

export function NextMonths({ months }: { months: YearOverview["upcoming"] }) {
  return (
    <Scene name="year/next" className="section curved night">
      <h2 className="arrive">Próximos meses</h2>
      <div className="next-months">
        {months.map(({ month, free, committed }, i) => {
          const short = Number(free) < 0;
          const total = Number(free) + Number(committed);
          const share = short || total <= 0 ? 0 : (Number(free) / total) * 100;
          return (
            <div
              key={month}
              className="arrive"
              style={{ "--i": i * 2 + 1, "--p": share } as CSSProperties}
            >
              <b>{monthName(month)}</b>
              <span>{short ? "Vai faltar" : "Vai sobrar para gastar"}</span>
              <strong>
                <MoneyText value={short ? negate(free) : free} run={1000} delay={150 + i * 160} />
              </strong>
              <span className="meter">
                <i />
              </span>
              <span>{formatReais(committed)} já comprometidos com fixos e parcelas</span>
            </div>
          );
        })}
      </div>
    </Scene>
  );
}
