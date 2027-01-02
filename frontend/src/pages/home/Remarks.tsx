import type { CSSProperties } from "react";
import type { Remark } from "../../api";
import { Scene } from "../../motion/Scene";
import { CategoryIcon } from "../../ui/CategoryIcon";
import type { IconName } from "../../ui/icons";
import { remarkText } from "./remark-text";

const ICONS: Partial<Record<Remark["kind"], IconName>> = {
  per_day: "dia",
  out_of_money: "dia",
  less_than_before: "desce",
  more_than_before: "sobe",
  month_closed: "cofre",
};

interface Props {
  remarks: Remark[];
  month: string;
  today: string;
  onPick: (category: string | null) => void;
}

export function Remarks({ remarks, month, today, onPick }: Props) {
  if (!remarks.length) return null;
  return (
    <Scene name="home/remarks" className="section remarks-section">
      <h2 className="arrive">O Pigbot reparou</h2>
      <div className="remarks">
        {remarks.map((remark, index) => (
          <button
            key={`${remark.kind}/${remark.category}`}
            type="button"
            className="remark"
            style={{ "--i": index } as CSSProperties}
            onClick={() => onPick(remark.category)}
          >
            <CategoryIcon category={remark.category ?? "Dinheiro"} icon={ICONS[remark.kind]} />
            <span>{remarkText(remark, month, today)}</span>
          </button>
        ))}
      </div>
    </Scene>
  );
}
