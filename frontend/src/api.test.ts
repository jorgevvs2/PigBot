import { expect, test } from "vitest";
import { latestFirst, type Occurrence } from "./api";

test("the last entries to happen come first, whatever their due dates", () => {
  const entry = (description: string, occurred_on: string | null, due_date: string, time = "10") =>
    ({
      description,
      occurred_on,
      due_date,
      created_at: `2026-12-20T${time}:00:00Z`,
    }) as Occurrence;
  const occurrences = [
    entry("cartão, antiga", "2026-12-02", "2027-01-10"),
    entry("só a fatura", null, "2027-01-10"),
    entry("aluguel, ainda não venceu", "2027-01-25", "2027-01-25"),
    entry("hoje, registrado antes", "2027-01-05", "2027-01-05", "09"),
    entry("hoje, registrado depois", "2027-01-05", "2027-01-05", "11"),
    entry("cartão, recente", "2026-12-30", "2027-01-10"),
  ];

  expect(latestFirst(occurrences, "2027-01-05").map((o) => o.description)).toEqual([
    "hoje, registrado depois",
    "hoje, registrado antes",
    "cartão, recente",
    "cartão, antiga",
    "aluguel, ainda não venceu",
    "só a fatura",
  ]);
  expect(occurrences[0]!.description).toBe("cartão, antiga");
});
