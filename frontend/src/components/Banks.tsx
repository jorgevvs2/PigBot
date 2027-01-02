import { Link } from "react-router";
import type { PaymentTotal } from "../api";
import { formatMoney } from "../format";
import { pathOf } from "../routes";
import { Icon } from "./Icon";

const CARDS = [
  { name: "Itaú", className: "itau" },
  { name: "Mercado Pago", className: "mercado-pago" },
  { name: "Nubank", className: "nubank" },
];

export function ledgerOf(month: string, payment: string): string {
  return pathOf(month, "movimentacoes", new URLSearchParams({ pagamento: payment }));
}

/** The couple's credit cards. Each one opens its purchases. */
export function Banks({ payments, month }: { payments: PaymentTotal[]; month: string }) {
  return (
    <div className="banks">
      {CARDS.map(({ name, className }) => {
        const use = payments.find((p) => p.payment_method === name);
        return (
          <Link key={name} className={`bank ${className}`} to={ledgerOf(month, name)}>
            <strong>
              {name}
              <Icon name="card" />
            </strong>
            <small>Total de compras do mês</small>
            <span className="bank-total">{formatMoney(use?.total ?? "0")}</span>
            <small className="bank-foot">
              <span>{use?.count === 1 ? "1 compra" : `${use?.count ?? 0} compras`}</span>
              {use && Number(use.third_party) > 0 && (
                <span>{formatMoney(use.third_party)} de terceiros</span>
              )}
            </small>
          </Link>
        );
      })}
    </div>
  );
}
