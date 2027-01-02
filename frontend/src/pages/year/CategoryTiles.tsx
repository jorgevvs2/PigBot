import type { CSSProperties } from "react";
import type { YearOverview } from "../../api";
import { formatReais } from "../../format";
import { Scene } from "../../motion/Scene";
import { CategoryIcon } from "../../ui/CategoryIcon";
import { lookOf } from "../../ui/categories";

export function CategoryTiles({ categories }: Pick<YearOverview, "categories">) {
  const largest = Number(categories[0]!.total);
  return (
    <Scene name="year/categories" className="section year-categories">
      <header className="arrive">
        <h2>Gastos por categoria</h2>
      </header>
      <div className="tiles category-tiles">
        {categories.map(({ category, total, percent, monthly }, i) => {
          const share = largest > 0 ? (Number(total) / largest) * 100 : 0;
          return (
            <div
              key={category}
              className={`box tile category-tile cat-${lookOf(category).color} arrive`}
              style={{ "--i": i + 1, "--p": Math.max(0, share) } as CSSProperties}
            >
              <CategoryIcon category={category} />
              <span>{category}</span>
              <b>{formatReais(total)}</b>
              <small>
                {percent}% do total
                <br />
                {formatReais(monthly)} por mês
              </small>
              <span className="meter">
                <i />
              </span>
            </div>
          );
        })}
      </div>
    </Scene>
  );
}
