import { useId, type ReactNode } from "react";

export function FieldError({ id, text }: { id: string; text: string | undefined }) {
  return text ? (
    <p id={id} className="field-error">
      {text}
    </p>
  ) : null;
}

interface FieldProps {
  label: string;
  error?: string;
  children: (input: {
    id: string;
    className: string | undefined;
    "aria-invalid": boolean | undefined;
    "aria-describedby": string | undefined;
  }) => ReactNode;
}

/** A label, its input and what is wrong with it. */
export function Field({ label, error, children }: FieldProps) {
  const id = useId();
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {children({
        id,
        className: error ? "invalid" : undefined,
        "aria-invalid": error ? true : undefined,
        "aria-describedby": error ? `${id}-error` : undefined,
      })}
      <FieldError id={`${id}-error`} text={error} />
    </div>
  );
}

interface TextProps {
  label: string;
  value: string;
  onChange: (value: string) => void;
  error?: string;
  placeholder?: string;
  maxLength?: number;
  type?: "text" | "date" | "month" | "number";
  min?: string | number;
  max?: string | number;
}

export function TextInput({ label, value, onChange, error, type = "text", ...rest }: TextProps) {
  return (
    <Field label={label} error={error}>
      {(input) => (
        <input
          {...input}
          {...rest}
          type={type}
          inputMode={type === "number" ? "numeric" : undefined}
          autoComplete="off"
          value={value}
          onChange={(event) => onChange(event.target.value)}
        />
      )}
    </Field>
  );
}
