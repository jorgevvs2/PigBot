import type { ApiError } from "../api";
import { EmptyPage } from "./EmptyState";

interface Props {
  error: ApiError | null;
  onRetry: () => void;
}

/** In place of the whole page: a zero on screen would look like a real amount. */
export function LoadError({ error, onRetry }: Props) {
  // The server explains what it refuses. Without an answer, it is the connection.
  const refused = error && error.status >= 400 && error.status < 500;
  return (
    <div className="page" role="alert">
      <EmptyPage
        mood="scared"
        title="Não conseguimos buscar as contas"
        text={
          refused ? error.message : "Nada foi perdido. Confira a internet e tente de novo."
        }
      >
        <button type="button" className="solid-button" onClick={onRetry}>
          Tentar de novo
        </button>
      </EmptyPage>
    </div>
  );
}

/** When what is on screen was fetched before the failure. */
export function OldDataNotice({ onRetry }: { onRetry: () => void }) {
  return (
    <p className="old-data" role="status">
      Sem conexão. Estes dados podem estar antigos.
      <button type="button" className="text-button" onClick={onRetry}>
        Tentar de novo
      </button>
    </p>
  );
}
