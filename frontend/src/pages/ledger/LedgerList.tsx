import { useState, type CSSProperties } from "react";
import type { Card, Movement } from "../../api";
import { dayText } from "./day-text";
import { LedgerEntry } from "./LedgerEntry";
import { dateOf, dayName, dayOfMonth } from "./texts";

const DAYS_AT_FIRST = 4;

export interface LedgerProps {
  items: Movement[];
  cards: Card[];
  month: string;
  today: string;
  voucher: boolean;
}

export function byDay(items: Movement[], month: string): Map<string, Movement[]> {
  const days = new Map<string, Movement[]>();
  for (const item of items) {
    const date = dateOf(item, month);
    days.set(date, [...(days.get(date) ?? []), item]);
  }
  return days;
}

interface Props extends LedgerProps {
  /** Starts with the last few days, with a button for the others. */
  short: boolean;
}

export function LedgerList({ items, short, ...shared }: Props) {
  const { month, today, voucher } = shared;
  const [earlier, setEarlier] = useState(false);
  const [later, setLater] = useState(false);
  const days = [...byDay(items, month)].sort(([a], [b]) => b.localeCompare(a));
  const past = days.filter(([date]) => date <= today);
  const coming = days.filter(([date]) => date > today);
  // In a month that did not start, there is nothing else to show.
  const hideComing = short && !later && past.length > 0 && coming.length > 0;
  const hidePast = short && !earlier && past.length > DAYS_AT_FIRST;
  const shown = [
    ...(hideComing ? [] : coming),
    ...(hidePast ? past.slice(0, DAYS_AT_FIRST) : past),
  ];

  return (
    <div className="ledger-list">
      {hideComing && (
        <div className="see-coming arrive">
          <button type="button" className="text-button" onClick={() => setLater(true)}>
            Ver o que ainda vem no mês
          </button>
        </div>
      )}
      {shown.map(([date, entries], index) => {
        const [name, week] = dayName(date, today);
        return (
          <section
            key={date}
            className="ledger-day arrive"
            style={{ "--i": Math.min(index, 6) } as CSSProperties}
          >
            <div>
              <strong>{dayOfMonth(date)}</strong>
              <b>
                {name}
                {week && <span className="wide">, {week}</span>}
              </b>
              <span>{dayText(entries, date > today, voucher)}</span>
            </div>
            <div>
              {entries.map((item) => (
                <LedgerEntry
                  key={`${item.entry_id}/${item.installment}`}
                  item={item}
                  signed
                  {...shared}
                />
              ))}
            </div>
          </section>
        );
      })}
      {hidePast && (
        <div className="see-more arrive i5">
          <button type="button" className="outline-button" onClick={() => setEarlier(true)}>
            Ver dias anteriores
          </button>
        </div>
      )}
    </div>
  );
}
