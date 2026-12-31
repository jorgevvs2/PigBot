import { Flower } from "./Art";

export function Loading() {
  return (
    <div className="loading" role="status">
      <Flower />
      <p>Carregando as contas…</p>
    </div>
  );
}
