import type { ApiError } from "../api";

interface Props {
  query: { error: ApiError | null; refetch: () => unknown };
}

export function LoadError({ query }: Props) {
  return (
    <div className="empty" role="alert">
      <p>{query.error?.message}</p>
      <button onClick={() => query.refetch()}>Tentar de novo</button>
    </div>
  );
}
