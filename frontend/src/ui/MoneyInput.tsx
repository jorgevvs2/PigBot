import { formatMoney } from "../format";
import { typeMoney } from "../money-input";
import { Field } from "./Field";

interface Props {
  label: string;
  /** Decimal text, as the API takes it. */
  value: string;
  onChange: (value: string) => void;
  error?: string;
  /** The big one, at the top of a panel. */
  big?: boolean;
}

export function MoneyInput({ label, value, onChange, error, big = false }: Props) {
  return (
    <Field label={label} error={error}>
      {({ className, ...input }) => (
        <input
          {...input}
          className={`${big ? "amount" : ""} ${className ?? ""}`}
          inputMode="numeric"
          autoComplete="off"
          value={formatMoney(value)}
          onChange={(event) => onChange(typeMoney(event.target.value))}
        />
      )}
    </Field>
  );
}
