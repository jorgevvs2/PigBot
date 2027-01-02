import { ICON_PATHS, type IconName } from "./icons";

/** Has the color of the text around it. The size comes from the CSS. */
export function Icon({ name }: { name: IconName }) {
  return (
    <svg className="symbol" viewBox="0 -960 960 960" aria-hidden="true">
      <path d={ICON_PATHS[name]} />
    </svg>
  );
}
