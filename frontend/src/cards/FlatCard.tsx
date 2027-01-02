import type { CardColor } from "../api";
import { MoneyText } from "../ui/MoneyText";
import { Relief } from "./Card3D";

interface Props {
  name: string;
  color: CardColor;
  caption: string;
  amount: string;
}

/** A card that does not move, for the preview while somebody fills in its form. */
export function FlatCard({ name, color, caption, amount }: Props) {
  return (
    <div className="card-preview" aria-hidden="true">
      <div className={`flat-card card-${color}`}>
        <span className="card-front">
          <Relief />
          <b>{name}</b>
          <i className="card-chip" />
          <small>{caption}</small>
          <strong>
            <MoneyText value={amount} />
          </strong>
        </span>
      </div>
    </div>
  );
}
