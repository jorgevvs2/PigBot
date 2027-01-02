import { useQueryClient } from "@tanstack/react-query";
import { useRef, useState, type DragEvent } from "react";
import { useNavigate } from "react-router";
import { downloadBackup, request, type ApiError } from "../api";
import { currentMonth, monthAndYear } from "../format";
import { pathOf } from "../routes";
import { plural } from "../text";
import { Chips } from "../ui/Chips";
import { Icon } from "../ui/Icon";
import { SidePanel, type PanelHandle } from "../ui/SidePanel";
import { usePhone } from "../ui/phone";
import { showToast } from "../ui/Toast";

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

interface Checked {
  fileName: string;
  content: Blob;
  merge: ImportResult;
  replace: ImportResult;
}

type Way = "merge" | "replace";

const send = (content: Blob, way: Way, dryRun: boolean) =>
  request<ImportResult>(
    "POST",
    `backup?replace=${way === "replace"}&dry_run=${dryRun}`,
    content,
  );

export function ImportPanel({ onClose }: { onClose: () => void }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const phone = usePhone();
  const panel = useRef<PanelHandle>(null);
  const input = useRef<HTMLInputElement>(null);
  const [checked, setChecked] = useState<Checked | null>(null);
  const [way, setWay] = useState<Way>("merge");
  const [busy, setBusy] = useState<"checking" | "saving" | null>(null);
  const [error, setError] = useState<{ title: string; text: string } | null>(null);

  async function check(file: File | undefined) {
    if (!file || busy) return;
    setBusy("checking");
    setError(null);
    try {
      // A copy, so that what is imported is exactly what was checked.
      const content = new Blob([await file.arrayBuffer()]);
      const [merge, replace] = await Promise.all([
        send(content, "merge", true),
        send(content, "replace", true),
      ]);
      setChecked({ fileName: file.name, content, merge, replace });
      setWay("merge");
    } catch (failure) {
      setChecked(null);
      setError({
        title: "Não deu para ler o arquivo",
        text: failure instanceof Error ? failure.message : "Escolha outro arquivo.",
      });
    } finally {
      setBusy(null);
    }
  }

  async function save() {
    if (!checked || busy) return;
    setBusy("saving");
    setError(null);
    try {
      // What is about to be erased stays in a file.
      if (way === "replace") await downloadBackup();
      const result = await send(checked.content, way, false);
      void client.invalidateQueries();
      showToast(`${plural(result.entries, "lançamento importado", "lançamentos importados")}.`);
      panel.current?.close(() => navigate(pathOf(result.first_month ?? currentMonth(), "")));
    } catch (failure) {
      setError({ title: "Não deu para importar", text: (failure as ApiError).message });
      setBusy(null);
    }
  }

  function onDrop(event: DragEvent) {
    event.preventDefault();
    void check(event.dataTransfer.files[0]);
  }

  const result = checked?.[way];
  return (
    <SidePanel ref={panel} title="Importar" onClose={onClose} onSubmit={save}>
      <input
        ref={input}
        type="file"
        accept=".json,application/json"
        hidden
        aria-label="Arquivo para importar"
        onChange={(event) => {
          void check(event.target.files?.[0]);
          event.target.value = "";
        }}
      />
      {error && (
        <div className="error-strip" role="alert">
          <b>{error.title}</b>
          {error.text}
        </div>
      )}
      {!checked || !result ? (
        <>
          <div
            className="drop-zone"
            onDragOver={(event) => event.preventDefault()}
            onDrop={onDrop}
          >
            <Icon name="importar" />
            <b role="status">
              {busy
                ? "Conferindo o arquivo…"
                : phone
                  ? "Escolha um arquivo"
                  : "Solte o arquivo aqui"}
            </b>
            <p className="support">O arquivo .json que o “Exportar” baixa</p>
            <button
              type="button"
              className="solid-button"
              disabled={busy !== null}
              onClick={() => input.current?.click()}
            >
              Escolher arquivo
            </button>
          </div>
          <p className="support">
            Antes de entrar nas contas, você confere tudo. Nada muda até confirmar.
          </p>
        </>
      ) : (
        <>
          <div className="chosen-file">
            <div>
              <b>{checked.fileName}</b>
              <span className="support">{contentsOf(result)}</span>
            </div>
            <button
              type="button"
              className="text-button"
              disabled={busy !== null}
              onClick={() => input.current?.click()}
            >
              Trocar
            </button>
          </div>
          <Chips
            label="Como importar?"
            showLabel
            options={[
              { value: "merge", label: "Adicionar e atualizar" },
              { value: "replace", label: "Substituir tudo" },
            ]}
            value={way}
            onChange={setWay}
          />
          <div className="after after-two" role="status">
            <div>
              <span>São novos</span>
              <strong>{result.created}</strong>
            </div>
            <div>
              <span>Já estavam aqui</span>
              <strong>{result.updated}</strong>
            </div>
            {way === "replace" && (
              <div>
                <span>Serão apagados</span>
                <strong>{result.removed}</strong>
              </div>
            )}
          </div>
          <p className="support hint">
            {way === "replace"
              ? "Lançamentos, metas, investimentos, limites e vale passam a ser só os do arquivo. Antes, uma cópia das contas de agora é baixada."
              : `O que não está no arquivo continua como está.${result.updated > 0 ? " O que já estava aqui fica com os dados do arquivo." : ""}`}
          </p>
          {result.possible_duplicates > 0 && (
            <div className="error-strip">
              <b>Pode haver repetidos</b>
              {plural(
                result.possible_duplicates,
                "lançamento novo parece já existir e ficaria",
                "lançamentos novos parecem já existir e ficariam",
              )}{" "}
              em dobro. Para evitar isso, escolha “Substituir tudo”.
            </div>
          )}
          {result.warnings.length > 0 && (
            <ul className="support import-warnings">
              {result.warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          )}
          <button className="action-button save" disabled={busy !== null}>
            {way === "replace"
              ? "Substituir tudo"
              : `Importar ${plural(result.entries, "lançamento", "lançamentos")}`}
          </button>
        </>
      )}
    </SidePanel>
  );
}

function contentsOf(result: ImportResult): string {
  const entries = plural(result.entries, "lançamento", "lançamentos");
  const goals = result.goals ? ` e ${plural(result.goals, "meta", "metas")}` : "";
  const since = result.first_month ? `, desde ${monthAndYear(result.first_month)}` : "";
  return `${entries}${goals}${since}`;
}
