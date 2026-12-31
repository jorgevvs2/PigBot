import { useEffect, useState, type CSSProperties } from "react";
import { motionAllowed } from "../motion";
import { Burst, Flower, Spark } from "./Art";

const PIECES = [
  { x: -41, y: -37, spin: -45, color: "var(--pink-strong)", Shape: Spark },
  { x: 12, y: -53, spin: 65, color: "#e9c86f", Shape: Burst },
  { x: 46, y: -19, spin: 110, color: "var(--leaf)", Shape: Spark },
  { x: 39, y: 30, spin: 45, color: "var(--pink-strong)", Shape: Flower },
  { x: -9, y: 48, spin: -80, color: "#e9c86f", Shape: Burst },
  { x: -50, y: 13, spin: 60, color: "var(--leaf)", Shape: Flower },
];

/** Throws little stars out of a checkbox when it is ticked. */
export function CheckBurst() {
  const [burst, setBurst] = useState<{ x: number; y: number; id: number } | null>(null);

  useEffect(() => {
    function onClick({ target }: Event) {
      if (!(target instanceof HTMLInputElement) || target.type !== "checkbox") return;
      // An open dialog is always drawn above the page, so the stars would be hidden behind it.
      if (!target.checked || target.closest("dialog") || !motionAllowed()) return;
      const box = target.getBoundingClientRect();
      setBurst((last) => ({
        x: box.left + box.width / 2,
        y: box.top + box.height / 2,
        id: (last?.id ?? 0) + 1,
      }));
    }
    // Not "change": by then React has already put the box back to the saved value.
    document.addEventListener("click", onClick, true);
    return () => document.removeEventListener("click", onClick, true);
  }, []);

  useEffect(() => {
    if (!burst) return;
    const timer = setTimeout(() => setBurst(null), 900);
    return () => clearTimeout(timer);
  }, [burst]);

  if (!burst) return null;
  return (
    <div
      key={burst.id}
      className="check-burst"
      aria-hidden="true"
      style={{ left: burst.x, top: burst.y }}
    >
      {PIECES.map(({ x, y, spin, color, Shape }, index) => (
        <span
          key={index}
          style={
            {
              color,
              "--dx": `${x}px`,
              "--dy": `${y}px`,
              "--spin": `${spin}deg`,
              "--delay": `${index * 17}ms`,
            } as CSSProperties
          }
        >
          <Shape />
        </span>
      ))}
    </div>
  );
}
