import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, type ChangeEvent } from "react";
import { useNavigate } from "react-router";
import { downloadBackup, request } from "../api";
import { currentMonth } from "../format";
import { Dialog } from "./Dialog";
import { Icon } from "./Icon";
import { showToast } from "./Toast";

interface ImportResult {
  name: string;
  entries: number;
  goals: number;
  created: number;
  updated: number;
  removed: number;
  possible_duplicates: number;
  first_month: string | null;
  warnings: string[];
}

function send(file: Blob, replace: boolean, dryRun: boolean): Promise<ImportResult> {
  return request("POST", `backup?replace=${replace}&dry_run=${dryRun}`, file);
}

function count(amount: number, one: string, many: string): string {
  return `${amount} ${amount === 1 ? one : many}`;
}

export function BackupActions() {
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<Blob | null>(null);
  const [exporting, setExporting] = useState(false);

  async function choose(event: ChangeEvent<HTMLInputElement>) {
    const chosen = event.target.files?.[0];
    if (!chosen) return;
    // A copy, so that what is imported is exactly what was checked.
    const content = await chosen.arrayBuffer();
    event.target.value = "";
    setFile(new Blob([content]));
  }

  async function save() {
    setExporting(true);
    try {
      await downloadBackup();
      showToast("Backup exportado");
    } catch (e) {
      showToast((e as Error).message, "error");
    } finally {
      setExporting(false);
    }
  }

  return (
    <>
      <button onClick={() => input.current?.click()}>
        <Icon name="upload" />
        Importar
      </button>
      <button onClick={save} disabled={exporting}>
        <Icon name="download" />
        Exportar
      </button>
      <input
        ref={input}
        type="file"
        accept=".json,application/json"
        hidden
        aria-label="Arquivo de backup"
        onChange={choose}
      />
      {file && <ImportDialog file={file} onClose={() => setFile(null)} />}
    </>
  );
}

function ImportDialog({ file, onClose }: { file: Blob; onClose: () => void }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const [previews, setPreviews] = useState<{ merge: ImportResult; replace: ImportResult } | null>(
    null,
  );
  const [replace, setReplace] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let current = true;
    Promise.all([send(file, false, true), send(file, true, true)]).then(
      ([merge, whole]) => current && setPreviews({ merge, replace: whole }),
      (e: Error) => current && setError(e.message),
    );
    return () => {
      current = false;
    };
  }, [file]);

  async function confirm() {
    setBusy(true);
    setError("");
    try {
      // What is about to be erased stays in a file.
      if (replace) await downloadBackup();
      const result = await send(file, replace, false);
      void client.invalidateQueries();
      showToast("Dados importados");
      onClose();
      navigate(`/mes/${result.first_month ?? currentMonth()}`);
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  const preview = previews && (replace ? previews.replace : previews.merge);
  return (
    <Dialog title="Conferir importação" onClose={onClose}>
      <div className="import">
        {!preview && !error && <p role="status">Conferindo o arquivo…</p>}
        {preview && (
          <>
            <p>
              <strong>{preview.name}</strong>:{" "}
              {count(preview.entries, "lançamento", "lançamentos")} e{" "}
              {count(preview.goals, "meta", "metas")}.
            </p>
            <div className="filters" role="group" aria-label="Como importar">
              <button aria-pressed={!replace} disabled={busy} onClick={() => setReplace(false)}>
                Adicionar e atualizar
              </button>
              <button aria-pressed={replace} disabled={busy} onClick={() => setReplace(true)}>
                Substituir tudo
              </button>
            </div>
            <dl className="lines">
              <div>
                <dt>Novos</dt>
                <dd>{preview.created}</dd>
              </div>
              <div>
                <dt>Atualizados com os dados do arquivo</dt>
                <dd>{preview.updated}</dd>
              </div>
              <div>
                <dt>Apagados</dt>
                <dd>{preview.removed}</dd>
              </div>
            </dl>
            {preview.possible_duplicates > 0 && (
              <p className="error">
                {count(
                  preview.possible_duplicates,
                  "lançamento novo parece já existir e ficaria",
                  "lançamentos novos parecem já existir e ficariam",
                )}{" "}
                em dobro. Para evitar isso, escolha “Substituir tudo”.
              </p>
            )}
            {preview.warnings.length > 0 && (
              <ul className="hint">
                {preview.warnings.map((warning) => (
                  <li key={warning}>{warning}</li>
                ))}
              </ul>
            )}
            <p className="hint">
              {replace
                ? "Lançamentos, metas, investimentos, limites e Alelo passam a ser só os do arquivo. Antes, um backup dos dados atuais é baixado."
                : "O que não está no arquivo continua como está."}
            </p>
          </>
        )}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <div className="actions">
          {preview && (
            <button className={replace ? "danger" : "primary"} disabled={busy} onClick={confirm}>
              {replace ? "Substituir tudo" : "Importar"}
            </button>
          )}
          <button disabled={busy} onClick={onClose}>
            Cancelar
          </button>
        </div>
      </div>
    </Dialog>
  );
}
