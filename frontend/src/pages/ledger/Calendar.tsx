import { useState, type CSSProperties } from "react";
import { calendarOf, formatReais } from "../../format";
import { dayText } from "./day-text";
import { dayTotals, dotSize } from "./filters";
import { LedgerEntry } from "./LedgerEntry";
import { byDay, type LedgerProps } from "./LedgerList";
import { dayName, dayOfMonth } from "./texts";

const WEEK = ["dom", "seg", "ter", "qua", "qui", "sex", "sáb"];

export function Calendar({ items, ...shared }: LedgerProps) {
  const { month, today, voucher } = shared;
  const { blanks, days } = calendarOf(month);
  const after = (7 - ((blanks + days.length) % 7)) % 7;
  const entries = byDay(items, month);
  const used = [...entries.keys()].sort();
  const [picked, setPicked] = useState("");
  const chosen = entries.has(picked)
    ? picked
    : (used.findLast((date) => date <= today) ?? used[0]!);
  const ofDay = entries.get(chosen) ?? [];
  const [name, week] = dayName(chosen, today);

  let dots = 0;
  const dot = (amount: string, scale: number, className?: string) =>
    Number(amount) > 0 && (
      <i
        className={className}
        style={{ "--i": dots++, "--d": `${dotSize(amount) * scale}px` } as CSSProperties}
      />
    );

  return (
    <div className="calendar">
      <div
        className={`calendar-grid arrive${blanks + days.length > 35 ? " six-weeks" : ""}`}
        role="group"
        aria-label="Dias do mês"
      >
        {WEEK.map((day) => (
          <span key={day} aria-hidden="true">
            {day}
          </span>
        ))}
        {Array.from({ length: blanks }, (_, index) => (
          <em key={`before${index}`} />
        ))}
        {days.map((date) => {
          const inDay = entries.get(date);
          const day = dayOfMonth(date);
          if (!inDay) {
            return (
              <button key={date} type="button" disabled>
                {day}
              </button>
            );
          }
          const totals = dayTotals(inDay, voucher);
          // Two of them share the room of one, without covering the number.
          const scale = Number(totals.in) > 0 && Number(totals.out) > 0 ? 0.65 : 1;
          return (
            <button
              key={date}
              type="button"
              className={date > today ? "has-entries coming" : "has-entries"}
              aria-pressed={date === chosen}
              aria-label={labelOf(day, totals, voucher)}
              onClick={() => setPicked(date)}
            >
              {day}
              <span className="dots">
                {dot(totals.in, scale, "dot-in")}
                {dot(totals.out, scale)}
              </span>
            </button>
          );
        })}
        {Array.from({ length: after }, (_, index) => (
          <em key={`after${index}`} />
        ))}
      </div>
      <div key={chosen} className="day-entries" aria-live="polite">
        <strong>{dayOfMonth(chosen)}</strong>
        <b className="i1">{[name, week].filter(Boolean).join(", ")}</b>
        <p className="support i1">{dayText(ofDay, chosen > today, voucher)}</p>
        {ofDay.map((item, index) => (
          <LedgerEntry
            key={`${item.entry_id}/${item.installment}`}
            item={item}
            signed={false}
            order={index + 2}
            {...shared}
          />
        ))}
      </div>
    </div>
  );
}

function labelOf(day: number, totals: { out: string; in: string }, voucher: boolean): string {
  const out = Number(totals.out) > 0 ? `, ${voucher ? "usamos" : "saiu"} ${formatReais(totals.out)}` : "";
  const income = Number(totals.in) > 0 ? `, entrou ${formatReais(totals.in)}` : "";
  return `Dia ${day}${out}${income}`;
}
