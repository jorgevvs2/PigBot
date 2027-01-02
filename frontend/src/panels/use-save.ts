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

  function save(request: Parameters<typeof change.mutate>[0], message: string, then?: () => void) {
    if (change.isPending) return;
    change.mutate(request, {
      onSuccess: () => {
        showToast(message);
        panel.current?.close(then);
      },
      onError: (error) => setFailure(textOf(error)),
    });
  }
  return { panel, save, failure, saving: change.isPending };
}
