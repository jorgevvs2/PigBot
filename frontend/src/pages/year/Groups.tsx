import { useState, type CSSProperties } from "react";
import type { YearAmounts, YearGroup, YearLine } from "../../api";
import { Scene } from "../../motion/Scene";
import { Switch } from "../../ui/Chips";
import { Icon } from "../../ui/Icon";
import { ICON_NAMES, type IconName } from "../../ui/icons";
import { MoneyText } from "../../ui/MoneyText";
import { usePhone } from "../../ui/phone";
import type { YearTime } from "./year-text";

type Period = keyof YearAmounts;

const NAMES: Record<string, string> = {
  income: "Recebemos",
  home: "Contas da casa",
  other: "Outros compromissos",
};
const PERIODS: Record<YearTime, { value: Period; label: string }[]> = {
  past: [
    { value: "until_today", label: "No ano" },
    { value: "monthly", label: "Por mês" },
  ],
  current: [
    { value: "until_today", label: "Até hoje" },
    { value: "monthly", label: "Por mês" },
    { value: "until_december", label: "Até dezembro" },
  ],
  future: [{ value: "until_december", label: "Até dezembro" }],
};

export function Groups({ groups, time }: { groups: YearGroup[]; time: YearTime }) {
  const [chosen, setChosen] = useState<Period>("until_today");
  const periods = PERIODS[time];
  const period = periods.some(({ value }) => value === chosen) ? chosen : periods[0]!.value;
  const shown = groups.filter((group) => group.lines.length);
  if (!shown.length) return null;
  return (
    <Scene name="year/summary" className="section year-summary">
      <header className="arrive">
        <h2>No ano todo</h2>
        {periods.length > 1 && (
          <Switch
            label="Período dos valores"
            className="switch period-switch"
            options={periods}
            value={period}
            onChange={setChosen}
          />
        )}
      </header>
      <div className="year-groups">
        {shown.map((group, i) => (
          <Group key={group.key} group={group} period={period} index={i} />
        ))}
      </div>
    </Scene>
  );
}

interface GroupProps {
  group: YearGroup;
  period: Period;
  index: number;
}

function Group({ group, period, index }: GroupProps) {
  const phone = usePhone();
  const [open, setOpen] = useState(false);
  const name = NAMES[group.key] ?? group.key;
  return (
    <div
      className={`box year-group group-${group.key} arrive`}
      style={{ "--i": index + 1 } as CSSProperties}
    >
      <header>
        <h3>
          {phone ? (
            <button type="button" aria-expanded={open} onClick={() => setOpen(!open)}>
              {name}
            </button>
          ) : (
            name
          )}
        </h3>
        <strong>
          <MoneyText value={group[period]} run={600} />
        </strong>
      </header>
      <div className={open ? "fold open" : "fold"}>
        <div>
          <ul>
            {group.lines.map((line) => (
              <li key={`${line.icon} ${line.name}`}>
                <span className={`category-icon cat-${line.icon} line-${line.icon}`}>
                  <Icon name={iconOf(line.icon)} />
                </span>
                <span>
                  {line.name}
                  {line.separate && ", à parte"}
                  {period === "monthly" && line.ended && (
                    <small className="support"> (encerrado)</small>
                  )}
                </span>
                <LineAmount line={line} period={period} income={group.key === "income"} />
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}

function LineAmount({
  line,
  period,
  income,
}: {
  line: YearLine;
  period: Period;
  income: boolean;
}) {
  if (Number(line[period]) === 0 && Number(line.until_december) > 0)
    return <b className="still-empty">{income ? "ainda vai cair" : "ainda vai sair"}</b>;
  return (
    <b>
      <MoneyText value={line[period]} run={600} />
    </b>
  );
}

const iconOf = (icon: string): IconName =>
  ICON_NAMES.find((name) => name === icon) ?? "pontos";
