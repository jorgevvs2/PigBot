import type { CSSProperties } from "react";
import { StatusPill } from "../ui/StatusPill";
import type { CardView } from "./view";

interface Props {
  card: CardView;
  /** Without the day, for the small cards. */
  short?: boolean;
  className?: string;
}

export function CardState({ card, short = false, className = "" }: Props) {
  // Without dates the text asks for them, which is too long for a small card.
  const brief = card.status ? card.text.split(",")[0] : card.short;
  return (
    <div className={`card-state ${className}`}>
      <p>
        {card.status && <StatusPill status={card.status} />}
        <span>{short ? brief : card.text}</span>
      </p>
      {!!card.progress && (
        <span className="deadline" style={{ "--p": card.progress } as CSSProperties}>
          <i />
        </span>
      )}
      <small>{card.detail}</small>
    </div>
  );
}
