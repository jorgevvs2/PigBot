import { useSyncExternalStore } from "react";

const query = matchMedia("(max-width: 819px)");

function listen(changed: () => void) {
  query.addEventListener("change", changed);
  return () => query.removeEventListener("change", changed);
}

/** For what changes in the page itself. What only changes its look stays in the CSS. */
export const usePhone = () => useSyncExternalStore(listen, () => query.matches);
