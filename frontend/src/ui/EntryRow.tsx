import type { CSSProperties, ReactNode } from "react";
import { MoneyText } from "./MoneyText";

interface Props {
  icon: ReactNode;
  name: string;
  detail: string;
  state?: string;
  amount: string;
  sign?: "in" | "out";
  order?: number;
  /** With it, the row is a button that opens something below it. */
  onToggle?: () => void;
  open?: boolean;
}

export function EntryRow(props: Props) {
  const { icon, name, detail, state = "", amount, sign, order = 0, onToggle, open } = props;
  const style = { "--i": order } as CSSProperties;
  const content = (
    <>
      {icon}
      <span className="entry-name">
        <b>{name}</b>
        <small>{detail}</small>
      </span>
      <span className="entry-state">{state}</span>
      <strong className={sign === "in" ? "entry-in" : undefined}>
        {sign === "in" ? "+ " : sign === "out" ? "− " : ""}
        <MoneyText value={amount} />
      </strong>
    </>
  );
  return onToggle ? (
    <button
      type="button"
      className="entry-row"
      style={style}
      aria-expanded={open}
      onClick={onToggle}
    >
      {content}
    </button>
  ) : (
    <div className="entry-row" style={style}>
      {content}
    </div>
  );
}
