import { motionAllowed } from "../motion";

const KEY = "pigbot-intro";

/** Once per browser tab: entering the site, and not each reload. */
function pending(): boolean {
  try {
    return motionAllowed() && sessionStorage.getItem(KEY) === null;
  } catch {
    return false;
  }
}

export const hasOpening = pending();

let open: () => void;
/** The parts of the page only start to come in after the opening. */
export const opened = new Promise<void>((resolve) => (open = resolve));
if (!hasOpening) open!();

export function finishOpening() {
  open();
  try {
    sessionStorage.setItem(KEY, "1");
  } catch {
    // It just plays again after a reload.
  }
}
