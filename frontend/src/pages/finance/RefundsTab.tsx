import { AddEntry } from "../../components/AddEntry";
import { EntryList } from "../../components/EntryList";
import { Empty, Panel, Stat } from "../../components/Panel";
import { formatMoney } from "../../format";
import type { TabProps } from "../FinancePage";

export function RefundsTab({ data, month }: TabProps) {
  const { summary, people, occurrences } = data;
  return (
    <>
      <div className="thirds">
        <Stat
          label="Total a reembolsar"
          value={formatMoney(summary.third_party)}
          detail="Compras de terceiros"
          tone="pink"
          icon="repeat"
        />
        <Stat
          label="Já recebido"
          value={formatMoney(summary.third_party_received)}
          detail="Reembolsos confirmados"
          tone="lime"
          icon="check"
        />
        <Stat
          label="Falta receber"
          value={formatMoney(summary.third_party_pending)}
          detail={`${formatMoney(summary.third_party_fronted)} já pagos e não devolvidos`}
          tone="soft"
          icon="clock"
        />
      </div>
      <Panel
        title="Pessoas e compras"
        action={
          <AddEntry
            className="primary"
            month={month}
            label="Compra de terceiro"
            defaults={{ category: "Outros", third_party: true }}
          />
        }
      >
        {people.length === 0 && <Empty>Nenhuma compra de terceiros neste mês.</Empty>}
        {people.map(({ person, count, pending }) => (
          <section key={person} className="person">
            <header>
              <span className="avatar" aria-hidden="true">
                {person.charAt(0).toUpperCase()}
              </span>
              <h3>
                {person}
                <small>{count === 1 ? "1 compra" : `${count} compras`}</small>
              </h3>
              <strong>{formatMoney(pending)} a receber</strong>
            </header>
            <EntryList
              occurrences={occurrences.filter((o) => o.person === person)}
              month={month}
              refunds
            />
          </section>
        ))}
        <p className="hint">
          Marque aqui quando a pessoa devolver o dinheiro. O pagamento da compra é confirmado em
          Lançamentos. Estas compras aparecem nos cartões, mas ficam fora das despesas da família.
        </p>
      </Panel>
    </>
  );
}
