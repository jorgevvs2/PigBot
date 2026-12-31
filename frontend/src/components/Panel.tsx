import type { ReactNode } from "react";
import { Spark } from "./Art";
import { Icon, type IconName } from "./Icon";

interface PanelProps {
  title: string;
  action?: ReactNode;
  children: ReactNode;
}

export function Panel({ title, action, children }: PanelProps) {
  return (
    <section className="panel">
      <div className="panel-head">
        <h2>{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}

interface StatProps {
  label: string;
  value: string;
  detail: string;
  tone: "lime" | "pink" | "soft";
  icon: IconName;
}

export function Stat({ label, value, detail, tone, icon }: StatProps) {
  return (
    <section className={`stat ${tone}`}>
      <h2>{label}</h2>
      <Icon name={icon} />
      <p className="figure">{value}</p>
      <p>{detail}</p>
    </section>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return (
    <div className="empty">
      <Spark />
      {children}
    </div>
  );
}

export function Meter({ percent, over }: { percent: number; over?: boolean }) {
  return (
    <span className={over ? "meter over" : "meter"}>
      <span style={{ width: `${Math.min(100, Math.max(0, percent))}%` }} />
    </span>
  );
}
