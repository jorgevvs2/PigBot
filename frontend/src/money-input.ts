/** The largest amount that the API accepts, in cents. */
const MAX_CENTS = 999_999_999_999n;

function toCents(value: string): bigint {
  const [, sign, whole, cents = ""] = /^(-?)(\d+)(?:\.(\d{1,2}))?$/.exec(value) ?? [];
  if (whole === undefined) throw new Error(`Not an amount: ${value}`);
  const total = BigInt(whole) * 100n + BigInt(cents.padEnd(2, "0"));
  return sign ? -total : total;
}

function fromCents(cents: bigint): string {
  const digits = String(cents < 0n ? -cents : cents).padStart(3, "0");
  return `${cents < 0n ? "-" : ""}${digits.slice(0, -2)}.${digits.slice(-2)}`;
}

/** The digits fill the cents first, as in a card machine: "6200" becomes "62.00". */
export function typeMoney(digits: string): string {
  const typed = BigInt(digits.replace(/\D/g, "") || "0");
  return fromCents(typed > MAX_CENTS ? MAX_CENTS : typed);
}

/** Whole reais, the way the screens show amounts. Half goes away from zero. */
export function roundMoney(value: string): string {
  const cents = toCents(value);
  const reais = ((cents < 0n ? -cents : cents) + 50n) / 100n;
  return String(cents < 0n ? -reais : reais);
}

export function addMoney(a: string, b: string): string {
  return fromCents(toCents(a) + toCents(b));
}

export function negate(value: string): string {
  return fromCents(-toCents(value));
}

export function compareMoney(a: string, b: string): number {
  const difference = toCents(a) - toCents(b);
  return difference < 0n ? -1 : difference > 0n ? 1 : 0;
}
