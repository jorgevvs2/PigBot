import type { ReactNode } from "react";
import { Burst, Flower, Spark, Wave } from "./Art";

interface Props {
  eyebrow: string;
  title: ReactNode;
  text?: ReactNode;
  children?: ReactNode;
}

/** Pink banner that opens every page. */
export function Hero({ eyebrow, title, text, children }: Props) {
  return (
    <header className="hero">
      <Wave className="hero-wave" />
      <Burst className="hero-burst" />
      <Flower className="hero-flower" />
      <div className="hero-content">
        <p className="eyebrow">
          <Spark />
          {eyebrow}
        </p>
        <h1>{title}</h1>
        {text && <p className="hero-text">{text}</p>}
        {children && <div className="hero-actions">{children}</div>}
      </div>
    </header>
  );
}
