import type { Remark } from "../../api";
import { formatReais, nameOfMonth } from "../../format";

const lastDay = (month: string) =>
  new Date(Number(month.slice(0, 4)), Number(month.slice(5, 7)), 0).getDate();

export function remarkText(remark: Remark, month: string, today: string): string {
  const { kind, category } = remark;
  const amount = formatReais((remark.amount ?? "0.00").replace("-", ""));
  const other = remark.month ? nameOfMonth(remark.month) : "";
  const current = month === today.slice(0, 7);
  const withCategory = category ? ` com ${category.toLowerCase()}` : "";
  switch (kind) {
    case "over_limit":
      return `${category} passou ${amount} do limite. ${
        current ? `Vamos segurar até o dia ${lastDay(month)}?` : "Vale rever esse limite."
      }`;
    case "near_limit":
      return `${category} está quase no limite. Ainda cabem ${amount}.`;
    case "per_day":
      return `Até o fim do mês, dá para gastar ${amount} por dia.`;
    case "out_of_money":
      return "O dinheiro do mês acabou. Melhor esperar o próximo salário.";
    case "less_than_before":
      return `Gastamos ${amount} a menos${withCategory} do que em ${other}.`;
    case "more_than_before":
      return current && category
        ? `Este mês gastamos mais${withCategory}: ${amount} acima de ${other}.`
        : `Gastamos ${amount} a mais${withCategory} do que em ${other}.`;
    case "month_closed":
      return remark.amount?.startsWith("-")
        ? `O mês fechou devendo ${amount} para ${other}.`
        : `O mês fechou com ${amount}, que passaram para ${other}.`;
  }
}
