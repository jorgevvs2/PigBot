import { useState, type CSSProperties } from "react";
import type { KindTotal } from "../../api";
import { Scene } from "../../motion/Scene";
import { plural } from "../../text";
import { MoneyText } from "../../ui/MoneyText";

const NAMES = { fixed: "Fixos", installment: "Parcelados", single: "Gastos únicos" };

function detailOf({ kind, count, examples }: KindTotal): string {
  if (count === 0) return "Nada neste mês";
  if (kind === "installment") return plural(count, "parcela", "parcelas");
  if (kind === "single") return `${plural(count, "compra", "compras")} no mês`;
  const names = examples.join(", ").toLowerCase();
  return names.charAt(0).toUpperCase() + names.slice(1);
}

export function KindBars({ kinds, spent }: { kinds: KindTotal[]; spent: string }) {
  const [chosen, setChosen] = useState<number | null>(null);
  const all = Number(spent) || 1;
  const long = kinds.some(({ total }) => Number(total) >= 100_000);
  return (
    <Scene name="home/kinds" className="section kinds-section">
      <h2 className="arrive">De que tipo foram os gastos</h2>
      <div className="kind-bars" aria-hidden="true">
        {kinds.map(({ kind, total }, i) => (
          <i
            key={kind}
            className={chosen === i ? "chosen" : undefined}
            style={{ "--i": i, "--k": `var(--ti${i})`, "--f": Number(total) } as CSSProperties}
            onPointerEnter={() => setChosen(i)}
            onPointerLeave={() => setChosen(null)}
          />
        ))}
      </div>
      <div className={long ? "kind-texts long-money" : "kind-texts"}>
        {kinds.map((item, i) => (
          <div
            key={item.kind}
            className="arrive"
            style={{ "--i": i * 3 + 2, "--k": `var(--ti${i})` } as CSSProperties}
          >
            <b>
              <i />
              {NAMES[item.kind]}
            </b>
            <strong>
              <MoneyText value={item.total} run={900} delay={200 + i * 260} />
            </strong>
            <small>
              {Math.round((Number(item.total) / all) * 100)}%
              <span className="wide">
                {i === 0 && " do total"}. {detailOf(item)}
              </span>
            </small>
          </div>
        ))}
      </div>
    </Scene>
  );
}
