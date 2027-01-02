import { lookOf } from "./categories";
import { Icon } from "./Icon";
import type { IconName } from "./icons";

/** The name of a category, or one of "Dinheiro", "Pessoa", "Vale" and "Meta". */
export function CategoryIcon({ category, icon }: { category: string; icon?: IconName }) {
  const look = lookOf(category);
  return (
    <span className={`category-icon cat-${look.color}`}>
      <Icon name={icon ?? look.icon} />
    </span>
  );
}
