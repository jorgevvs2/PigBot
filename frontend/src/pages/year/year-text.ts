import { nameOfMonth } from "../../format";
import { capital } from "../../ui/MonthBar";

export type YearTime = "past" | "current" | "future";

export const monthName = (month: string) => capital(nameOfMonth(month));
