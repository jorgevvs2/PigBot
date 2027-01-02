import { useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { request } from "../api";
import { showToast } from "../ui/Toast";
import { SidePanel, type PanelHandle } from "../ui/SidePanel";

export function SignOutPanel({ onClose }: { onClose: () => void }) {
  const client = useQueryClient();
  const panel = useRef<PanelHandle>(null);
  const [busy, setBusy] = useState(false);

  async function signOut() {
    setBusy(true);
    try {
      await request("POST", "logout");
      client.clear();
      window.location.assign("/");
    } catch {
      setBusy(false);
      showToast("Não deu para sair. Tente de novo.", "error");
    }
  }

  return (
    <SidePanel ref={panel} title="Sair do Pigbot?" placement="center" onClose={onClose}>
      <p>As contas ficam guardadas. Para voltar, é só entrar com usuário e senha.</p>
      <div className="buttons">
        <button type="button" className="solid-button" disabled={busy} onClick={signOut}>
          Sair
        </button>
        <button
          type="button"
          className="outline-button"
          autoFocus
          onClick={() => panel.current?.close()}
        >
          Continuar aqui
        </button>
      </div>
    </SidePanel>
  );
}
