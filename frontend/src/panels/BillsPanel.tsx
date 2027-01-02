import { useChange, useGet, type Bill, type Card, type MonthData } from "../api";
import { MiniCard } from "../cards/MiniCard";
import { nameOfCard } from "../cards/view";
import { showToast } from "../components/Toast";
import { nameOfMonth, sumMoney } from "../format";
import { iconOfBill } from "../ui/categories";
import { CategoryIcon } from "../ui/CategoryIcon";
import { CheckBox } from "../ui/CheckBox";
import { MoneyText } from "../ui/MoneyText";
import { SidePanel } from "../ui/SidePanel";
import { dueText } from "./due-text";

interface Props {
  month: string;
  onClose: () => void;
}

const GROUPS: { name: string; late?: boolean; has: (bill: Bill) => boolean }[] = [
  { name: "Atrasadas", late: true, has: (bill) => !bill.paid && bill.late },
  { name: "Próximas", has: (bill) => !bill.paid && !bill.late },
  { name: "Já pagas", has: (bill) => bill.paid },
];

export function BillsPanel({ month, onClose }: Props) {
  const { data } = useGet<MonthData>(`months/${month}`);
  const cards = useGet<Card[]>("cards").data ?? [];
  const change = useChange();
  const bills = data?.bills ?? [];
  const sumOf = (paid: boolean) =>
    sumMoney(bills.filter((bill) => bill.paid === paid).map((bill) => bill.amount));

  function toggle(bill: Bill) {
    const request =
      bill.kind === "invoice"
        ? {
            path: `invoices/${encodeURIComponent(bill.card!)}/${bill.month}`,
            body: { paid: !bill.paid },
          }
        : {
            path: `entries/${bill.entry_id}/settlements/${bill.month}`,
            body: { settled: !bill.paid },
          };
    change.mutate(
      { method: "PUT", ...request },
      { onError: () => showToast("Não deu para salvar. Tente de novo.", "error") },
    );
  }

  return (
    <SidePanel title={`Contas de ${nameOfMonth(month)}`} onClose={onClose}>
      <div className="after after-two">
        <div>
          <span>Falta pagar</span>
          <strong>
            <MoneyText value={sumOf(false)} />
          </strong>
        </div>
        <div>
          <span>Já pagamos</span>
          <strong>
            <MoneyText value={sumOf(true)} />
          </strong>
        </div>
      </div>
      <p className="support hint">
        Estes valores já saíram do dinheiro que temos. Marcar como paga não muda a conta.
      </p>
      <div className="bill-list">
        {GROUPS.map(({ name, late, has }) => {
          const inGroup = bills.filter(has);
          if (!inGroup.length) return null;
          return (
            <div key={name}>
              <h3 className={late ? "late" : undefined}>
                {late && inGroup.length === 1 ? "Atrasada" : name}
              </h3>
              {inGroup.map((bill) => {
                const card = cards.find((one) => one.payment_method === bill.card);
                return (
                  <label key={bill.key} className="bill">
                    <input
                      type="checkbox"
                      checked={bill.paid}
                      disabled={change.isPending}
                      onChange={() => toggle(bill)}
                    />
                    <CheckBox />
                    {card ? (
                      <MiniCard color={card.color} />
                    ) : (
                      <CategoryIcon
                        category={bill.category ?? "Outras"}
                        icon={iconOfBill(bill.name)}
                      />
                    )}
                    <span>
                      <b>
                        {bill.kind === "invoice"
                          ? `Fatura do ${nameOfCard(cards, bill.card)}`
                          : bill.name}
                      </b>
                      <small className={late ? "late" : undefined}>
                        {data && dueText(bill, data.today)}
                      </small>
                    </span>
                    <strong>
                      <MoneyText value={bill.amount} />
                    </strong>
                  </label>
                );
              })}
            </div>
          );
        })}
      </div>
      {data && !bills.length && <p className="support">Nenhuma conta neste mês.</p>}
    </SidePanel>
  );
}
