import { useRef, useState } from "react";
import { backupName, downloadBackup, type ApiError } from "../api";
import { SidePanel, type PanelHandle } from "../ui/SidePanel";
import { showToast } from "../ui/Toast";

export function ExportPanel({ onClose }: { onClose: () => void }) {
  const panel = useRef<PanelHandle>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function download() {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      await downloadBackup();
      showToast("Arquivo baixado.");
      panel.current?.close();
    } catch (failure) {
      setError((failure as ApiError).message);
      setBusy(false);
    }
  }

  return (
    <SidePanel ref={panel} title="Exportar" onClose={onClose} onSubmit={download}>
      {error && (
        <div className="error-strip" role="alert">
          <b>Não deu para baixar</b>
          {error}
        </div>
      )}
      <p>
        Uma cópia completa das contas: lançamentos, cartões, faturas, metas, limites e vale, de
        todos os meses.
      </p>
      <div className="after file-name">
        <span>Arquivo</span>
        <strong>{backupName()}</strong>
      </div>
      <p className="support hint">
        Guarde em um lugar seguro. Para trazer tudo de volta, use “Importar” com este arquivo.
      </p>
      <button className="action-button save" disabled={busy}>
        {error ? "Tentar de novo" : "Baixar arquivo"}
      </button>
    </SidePanel>
  );
}
