import type { CardColor } from "../api";

export function MiniCard({ color }: { color: CardColor }) {
  return <span className={`mini-card card-${color}`} aria-hidden="true" />;
}
