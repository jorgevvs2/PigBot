import { useEffect, useRef, type CSSProperties } from "react";
import { formatMoney, formatReais } from "../format";
import { countUp } from "../motion/animate";
import { useArrived } from "../motion/Scene";

interface Props {
  value: string;
  cents?: boolean;
  /** How long the number runs when it appears and when it changes. Without it, it does not run. */
  run?: number;
  delay?: number;
  className?: string;
  style?: CSSProperties;
}

/** Whole reais on screen. The exact amount is in the title and in the screen reader. */
export function MoneyText({ value, cents = false, run, delay, className, style }: Props) {
  const number = useRef<HTMLSpanElement>(null);
  const shown = useRef(0);
  const arrived = useArrived();
  const exact = formatMoney(value);
  const text = cents ? exact : formatReais(value);

  useEffect(() => {
    if (!run || !arrived) return;
    return countUp(
      shown.current,
      Number(value),
      run,
      (now) => {
        shown.current = now;
        if (number.current)
          number.current.textContent = now === Number(value) ? text : formatReais(now.toFixed(2));
      },
      { delay },
    );
  }, [value, text, run, delay, arrived]);

  return (
    <span className={className} style={style} title={exact}>
      <span ref={number} aria-hidden="true">
        {text}
      </span>
      <span className="visually-hidden">{exact}</span>
    </span>
  );
}
