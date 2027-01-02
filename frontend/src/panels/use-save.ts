import { useRef, useState } from "react";
import { useChange, type ApiError } from "../api";
import { showToast } from "../components/Toast";
import type { PanelHandle } from "../ui/SidePanel";

const KEPT = "O que você escreveu continua aqui. Tente de novo.";

/** The server explains what it refuses. Any other failure may work the next time. */
function textOf(error: ApiError): string {
  return error.status === 422 || error.status === 409 || error.status === 403
    ? error.message
    : KEPT;
}

/** Saves what is in a panel. The panel only closes when it worked. */
export function useSave() {
  const panel = useRef<PanelHandle>(null);
  const change = useChange();
  const [failure, setFailure] = useState<string>();
  const [saving, setSaving] = useState(false);

  type Request = Parameters<typeof change.mutate>[0];

  /** With several requests, each one waits for the one before. */
  async function save(requests: Request | Request[], message: string, then?: () => void) {
    if (saving) return;
    setSaving(true);
    try {
      for (const request of [requests].flat()) await change.mutateAsync(request);
      showToast(message);
      panel.current?.close(then);
    } catch (error) {
      setFailure(textOf(error as ApiError));
      setSaving(false);
    }
  }
  return { panel, save, failure, saving };
}
