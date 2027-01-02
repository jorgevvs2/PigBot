import type { ReactNode } from "react";
import { PigbotWindow } from "../pigbot/PigbotWindow";
import type { Mood } from "../pigbot/moods";

interface Props {
  title: string;
  text: string;
  children?: ReactNode;
}

/** Inside a page that has its own title, when a part of it has nothing to show. */
export function EmptyState({ title, text, children }: Props) {
  return (
    <div className="empty empty-small">
      <PigbotWindow mood="neutral" />
      <div>
        <h2>{title}</h2>
        <p>{text}</p>
        <div className="buttons">{children}</div>
      </div>
    </div>
  );
}

interface PageProps extends Props {
  mood?: Mood;
  /** For a goal: Pigbot with the gauge, still empty. */
  gauge?: number;
}

/** The whole page, when there is nothing in it yet. */
export function EmptyPage({ title, text, mood, gauge, children }: PageProps) {
  return (
    <section className="band empty empty-full">
      <PigbotWindow mood={mood} gauge={gauge} />
      <div>
        <h1>{title}</h1>
        <p>{text}</p>
        {children && <div className="buttons">{children}</div>}
      </div>
    </section>
  );
}
