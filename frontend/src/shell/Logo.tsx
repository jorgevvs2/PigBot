import { useEffect, useRef, type MouseEvent } from "react";
import { Link, useNavigate } from "react-router";
import { motionAllowed } from "../motion";
import { pathOf } from "../routes";
import { LOGO } from "./logo-drawing";

interface Props {
  month: string;
  /** In ms: how much of the jump is seen before leaving. */
  wait?: number;
}

export function Logo({ month, wait = 380 }: Props) {
  const navigate = useNavigate();
  const timer = useRef<number>(undefined);
  const home = pathOf(month, "");
  useEffect(() => () => clearTimeout(timer.current), []);

  function jump(event: MouseEvent<HTMLAnchorElement>) {
    const otherTab = event.ctrlKey || event.metaKey || event.shiftKey || event.altKey;
    if (otherTab || !motionAllowed()) return;
    event.preventDefault();
    const logo = event.currentTarget;
    logo.classList.remove("jump");
    void logo.offsetWidth;
    logo.classList.add("jump");
    clearTimeout(timer.current);
    timer.current = window.setTimeout(() => void navigate(home), wait);
  }

  return (
    <Link
      className="logo tap"
      to={home}
      aria-label="Pigbot, ir para o Início"
      onClick={jump}
      dangerouslySetInnerHTML={{ __html: LOGO }}
    />
  );
}
