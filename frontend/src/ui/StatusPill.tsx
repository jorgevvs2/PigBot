export type Status = "open" | "closed" | "paid" | "late" | "voucher";

const LABELS: Record<Status, string> = {
  open: "Aberta",
  closed: "Fechada",
  paid: "Paga",
  late: "Atrasada",
  voucher: "Vale",
};

export function StatusPill({ status }: { status: Status }) {
  return <span className={`pill pill-${status}`}>{LABELS[status]}</span>;
}
