import type { ReactNode } from "react";
import { PigbotWindow } from "../pigbot/PigbotWindow";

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
