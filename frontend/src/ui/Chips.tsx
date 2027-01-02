import type { ReactNode } from "react";
import { Slider } from "./Slider";

interface Option<T> {
  value: T;
  label: string;
  art?: ReactNode;
}

interface Props<T> {
  label: string;
  /** Without it, only the screen reader has the label. */
  showLabel?: boolean;
  options: Option<T>[];
  value: T | T[];
  /** What was pressed. With several allowed, the caller adds or removes it. */
  onChange: (value: T) => void;
}

export function Chips<T extends string>({ label, showLabel, options, value, onChange }: Props<T>) {
  const chosen = Array.isArray(value) ? value : [value];
  return (
    <div>
      {showLabel && (
        <span className="field-label" aria-hidden="true">
          {label}
        </span>
      )}
      <div className="chips" role="group" aria-label={label}>
        {options.map((option) => (
          <button
            key={option.value}
            type="button"
            aria-pressed={chosen.includes(option.value)}
            onClick={() => onChange(option.value)}
          >
            {option.art}
            {option.label}
          </button>
        ))}
      </div>
    </div>
  );
}

/** Two or three ways of seeing the same thing. The colored shape slides to the chosen one. */
export function Switch<T extends string>({
  label,
  options,
  value,
  onChange,
  className,
}: Props<T> & { className: string }) {
  return (
    <div className={className} role="group" aria-label={label}>
      <Slider value={value as string} />
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          aria-label={option.art ? option.label : undefined}
          aria-pressed={option.value === value}
          onClick={() => onChange(option.value)}
        >
          {option.art}
          <span>{option.label}</span>
        </button>
      ))}
    </div>
  );
}
