import { Link } from "react-router";
import drawing from "../assets/logo/pigbot-horizontal.svg?raw";
import { pathOf } from "../routes";

export function Logo({ month }: { month: string }) {
  return (
    <Link
      className="logo tap"
      to={pathOf(month, "")}
      aria-label="Pigbot, ir para o Início"
      dangerouslySetInnerHTML={{ __html: drawing }}
    />
  );
}
