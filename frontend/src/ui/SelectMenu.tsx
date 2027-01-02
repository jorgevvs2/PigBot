import { useId, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { nextOption } from "../select-keys";

export interface SelectOption {
  value: string;
  label: string;
  art?: ReactNode;
}

interface Props {
  label: string;
  value: string;
  options: SelectOption[];
  onChange: (value: string) => void;
}

/** The list of the design in place of the one of the browser. */
export function SelectMenu({ label, value, options, onChange }: Props) {
  const id = useId();
  const button = useRef<HTMLButtonElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  const closedAt = useRef(0);
  const current = options.findIndex((option) => option.value === value);

  const items = () => [...list.current!.querySelectorAll<HTMLElement>("[role=option]")];

  function place() {
    const box = list.current!;
    const { left, top, bottom, width } = button.current!.getBoundingClientRect();
    const wide = Math.max(width, Math.min(230, innerWidth - 24));
    box.style.width = `${wide}px`;
    const height = box.offsetHeight;
    const above = bottom + 10 + height > innerHeight - 8 && top - 10 - height > 8;
    box.style.left = `${Math.max(12, Math.min(left - 10, innerWidth - wide - 12))}px`;
    box.style.top = `${above ? top - 10 - height : Math.min(bottom + 10, innerHeight - height - 8)}px`;
    box.classList.toggle("above", above);
  }

  function show() {
    // The same press that closed the list must not open it again.
    if (performance.now() - closedAt.current < 250) return;
    list.current!.showPopover();
    place();
    (items()[current] ?? items()[0])?.focus({ preventScroll: true });
  }

  function close() {
    list.current!.hidePopover();
    button.current!.focus({ preventScroll: true });
  }

  function choose(index: number) {
    close();
    const option = options[index];
    if (option && option.value !== value) onChange(option.value);
  }

  function onKeyDown(event: KeyboardEvent) {
    const all = items();
    const from = all.indexOf(document.activeElement as HTMLElement);
    if (event.key === "Enter" || event.key === " ") choose(from);
    else if (event.key === "Escape" || event.key === "Tab") close();
    else {
      const next = nextOption(
        options.map((option) => option.label),
        from,
        event.key,
      );
      if (next === null) return;
      all[next]?.focus();
    }
    event.preventDefault();
    event.stopPropagation();
  }

  return (
    <div className="field">
      <span id={`${id}-label`} className="field-label">
        {label}
      </span>
      <button
        ref={button}
        type="button"
        className="select-button"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={id}
        aria-labelledby={`${id}-label ${id}-value`}
        onClick={show}
        onKeyDown={(event) => {
          if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
          event.preventDefault();
          show();
        }}
      >
        {options[current]?.art}
        <span id={`${id}-value`}>{options[current]?.label}</span>
      </button>
      <div
        ref={list}
        id={id}
        className={open ? "select-list shown" : "select-list"}
        popover="auto"
        role="listbox"
        aria-labelledby={`${id}-label`}
        onToggle={(event) => {
          setOpen(event.newState === "open");
          if (event.newState === "closed") closedAt.current = performance.now();
        }}
        onKeyDown={onKeyDown}
      >
        {options.map((option, index) => (
          <div
            key={option.value}
            role="option"
            tabIndex={-1}
            aria-selected={index === current}
            onClick={() => choose(index)}
            onPointerMove={(event) => {
              if (event.pointerType === "mouse") event.currentTarget.focus({ preventScroll: true });
            }}
          >
            {option.art}
            <span>{option.label}</span>
            {index === current && (
              <svg className="select-check" viewBox="0 0 24 24" aria-hidden="true">
                <path d="M5 12.5l4.5 4.5L19 7.5" />
              </svg>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
