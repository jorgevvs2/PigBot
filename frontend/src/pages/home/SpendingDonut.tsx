import { useEffect, useRef } from "react";
import type { Spending } from "../../api";
import { animate, easeInOut } from "../../motion/animate";
import { useArrived } from "../../motion/Scene";
import { lookOf } from "../../ui/categories";

const INNER = 145;
const OUTER = 235;
/** Eases out going a little beyond the end. */
const spring = (x: number) => 1 + 2.4 * (x - 1) ** 3 + 1.4 * (x - 1) ** 2;

interface Props {
  rows: Spending[];
  chosen: string;
  onChoose: (category: string) => void;
}

interface Slice {
  value: number;
  radius: number;
}

function pathOfSlice(from: number, to: number, radius: number): string {
  const large = to - from > Math.PI ? 1 : 0;
  const at = (r: number, angle: number) =>
    `${(r * Math.cos(angle)).toFixed(2)} ${(r * Math.sin(angle)).toFixed(2)}`;
  return `M${at(radius, from)}A${radius} ${radius} 0 ${large} 1 ${at(radius, to)}L${at(INNER, to)}A${INNER} ${INNER} 0 ${large} 0 ${at(INNER, from)}Z`;
}

/** The list next to it has the same numbers, so this is only a drawing. */
export function SpendingDonut({ rows, chosen, onChoose }: Props) {
  const arrived = useArrived();
  const drawing = useRef<SVGSVGElement>(null);
  const slices = useRef(new Map<string, Slice>());
  const turn = useRef(arrived ? 1 : 0);

  function draw() {
    const all = [...slices.current.values()].reduce((sum, { value }) => sum + value, 0) || 1;
    let angle = -Math.PI / 2;
    for (const path of drawing.current!.querySelectorAll("path")) {
      const { value, radius } = slices.current.get(path.dataset.category!) ?? {
        value: 0,
        radius: OUTER,
      };
      const end = angle + (value / all) * Math.PI * 2 * Math.min(0.99999, turn.current);
      path.setAttribute("d", value > 0 ? pathOfSlice(angle, end, radius) : "");
      angle = end;
    }
  }

  const key = rows.map(({ category, spent }) => `${category}:${spent}`).join();
  useEffect(() => {
    const phone = matchMedia("(max-width: 819px)").matches;
    const targets = rows.map(({ category, spent }) => ({
      category,
      from: slices.current.get(category) ?? { value: Number(spent), radius: OUTER },
      to: { value: Number(spent), radius: category === chosen ? (phone ? 260 : 246) : OUTER },
    }));
    return animate(
      500,
      (x) => {
        slices.current = new Map(
          targets.map(({ category, from, to }) => [
            category,
            {
              value: Math.max(0, from.value + (to.value - from.value) * x),
              radius: from.radius + (to.radius - from.radius) * x,
            },
          ]),
        );
        draw();
      },
      { ease: spring },
    );
  }, [key, chosen]);

  useEffect(() => {
    if (!arrived || turn.current === 1) return;
    return animate(
      1300,
      (x) => {
        turn.current = x;
        draw();
      },
      { ease: easeInOut, delay: 150 },
    );
  }, [arrived]);

  return (
    <svg ref={drawing} viewBox="-262 -262 524 524" aria-hidden="true">
      {rows.map(({ category }) => (
        <path
          key={category}
          data-category={category}
          className={category === chosen ? "chosen" : undefined}
          style={{
            fill: `var(--${lookOf(category).color === "outras" ? "restaurante" : lookOf(category).color})`,
          }}
          onClick={() => matchMedia("(max-width: 819px)").matches && onChoose(category)}
        />
      ))}
    </svg>
  );
}
