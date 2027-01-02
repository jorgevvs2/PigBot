import type { CSSProperties } from "react";
import type { YearOverview } from "../../api";
import { formatReais } from "../../format";
import { Icon } from "../../ui/Icon";
import type { IconName } from "../../ui/icons";
import { monthName } from "./year-text";

interface Fact {
  icon: IconName;
  value: string;
  text: string;
  className?: string;
}

export function GoodToKnow({ overview }: { overview: YearOverview }) {
  const { average, most_expensive, cheapest, installment_share, receivable } = overview;
  const facts: Fact[] = [];
  if (Number(average) > 0)
    facts.push({
      icon: "dinheiro",
      value: formatReais(average),
      text: "é quanto gastamos por mês, em média",
    });
  if (most_expensive)
    facts.push({
      icon: "sobe",
      value: monthName(most_expensive.month),
      text: `foi o mês mais caro: ${formatReais(most_expensive.amount)}`,
      className: "fact-expensive",
    });
  if (cheapest)
    facts.push({
      icon: "desce",
      value: monthName(cheapest.month),
      text: `foi o mais econômico: ${formatReais(cheapest.amount)}`,
      className: "fact-cheap",
    });
  if (installment_share > 0)
    facts.push({
      icon: "parcelas",
      value: `${installment_share}%`,
      text: "de tudo que gastamos foi com parcelas",
    });
  if (Number(receivable) > 0)
    facts.push({
      icon: "pessoas",
      value: formatReais(receivable),
      text: "outras pessoas ainda vão nos devolver",
    });

  if (!facts.length) return null;
  return (
    <>
      <h2 className="good-title arrive i1">Bom saber</h2>
      <ul className="facts">
        {facts.map(({ icon, value, text, className = "" }, i) => (
          <li
            key={icon}
            className={`box arrive ${className}`}
            style={{ "--i": i + 2 } as CSSProperties}
          >
            <span className="category-icon">
              <Icon name={icon} />
            </span>
            <b>{value}</b>
            <span>{text}</span>
          </li>
        ))}
      </ul>
    </>
  );
}
