import { useState } from "react";
import { isExpense, isIncome } from "../../api";
import { AddEntry } from "../../components/AddEntry";
import { EntryList } from "../../components/EntryList";
import { Empty, Panel } from "../../components/Panel";
import { calendarOf, dayAndMonth, formatMoney, monthAndYear, today } from "../../format";
import type { TabProps } from "../FinancePage";

const WEEKDAYS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"];

export function CalendarTab({ data, month }: TabProps) {
  const [chosen, setChosen] = useState(today());
  const { blanks, days } = calendarOf(month);
  const selected = chosen.startsWith(month) ? chosen : days[0]!;
  const occurrences = data.occurrences.filter((o) => o.kind !== "opening_balance");
  const { voucher } = data;
  const creditDate = voucher && days[Math.min(voucher.credit_day, days.length) - 1];
  const onSelected = occurrences.filter((o) => o.due_date === selected);

  return (
    <div className="halves">
      <Panel title={monthAndYear(month)}>
        <p className="chart-legend">
          <span>
            <i className="dot-in" />
            Receitas
          </span>
          <span>
            <i className="dot-out" />
            Despesas
          </span>
          <span>
            <i className="dot-voucher" />
            Alelo
          </span>
        </p>
        <div className="calendar">
          {WEEKDAYS.map((name) => (
            <span key={name} className="weekday" aria-hidden="true">
              {name}
            </span>
          ))}
          {days.map((date, index) => {
            const items = occurrences.filter((o) => o.due_date === date);
            const count = items.length === 1 ? "1 item" : `${items.length} itens`;
            return (
              <button
                key={date}
                style={index === 0 ? { gridColumnStart: blanks + 1 } : undefined}
                aria-pressed={date === selected}
                aria-current={date === today() ? "date" : undefined}
                aria-label={`${dayAndMonth(date)}, ${count}${date === creditDate ? " e crédito do Alelo" : ""}`}
                onClick={() => setChosen(date)}
              >
                <strong>{index + 1}</strong>
                <span className="dots">
                  {items.some((o) => isIncome(o.kind)) && <i className="dot-in" />}
                  {items.some((o) => isExpense(o.kind)) && <i className="dot-out" />}
                  {date === creditDate && <i className="dot-voucher" />}
                </span>
                {items.length > 0 && <small>{count}</small>}
              </button>
            );
          })}
        </div>
      </Panel>
      <Panel
        title={dayAndMonth(selected)}
        action={<AddEntry month={month} label="Lançar" defaults={{ date: selected }} />}
      >
        <EntryList occurrences={onSelected} month={month} />
        {voucher && selected === creditDate && (
          <p className="credit-row">
            <span>
              <strong>Crédito do Alelo</strong>
              <small>{voucher.credit_received ? "Recebido" : "Pendente"}</small>
            </span>
            <strong>{formatMoney(voucher.credit)}</strong>
          </p>
        )}
        {onSelected.length === 0 && selected !== creditDate && (
          <Empty>Nenhum lançamento nesta data.</Empty>
        )}
      </Panel>
    </div>
  );
}
