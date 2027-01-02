import { useEffect, useRef, useState } from "react";
import { Icon } from "../ui/Icon";
import type { IconName } from "../ui/icons";

export interface MoreItem {
  icon: IconName;
  label: string;
  /** Only the panel of the phone has room for it. */
  detail: string;
  onSelect: () => void;
}

/** "Mais" on the computer. */
export function MoreMenu({ items }: { items: MoreItem[] }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    function onPointerDown(event: PointerEvent) {
      if (!box.current?.contains(event.target as Node)) setOpen(false);
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key !== "Escape") return;
      setOpen(false);
      button.current?.focus();
    }
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  return (
    <div
      ref={box}
      className="more"
      onBlur={(event) => {
        // Safari does not focus a clicked button, and then there is no related target.
        const next = event.relatedTarget;
        if (next && !event.currentTarget.contains(next)) setOpen(false);
      }}
    >
      <button ref={button} className="tap" aria-expanded={open} onClick={() => setOpen(!open)}>
        Mais
      </button>
      {open && (
        <ul className="more-list">
          {items.map(({ icon, label, onSelect }) => (
            <li key={label}>
              <button
                onClick={() => {
                  setOpen(false);
                  button.current?.focus();
                  onSelect();
                }}
              >
                <Icon name={icon} />
                {label}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** The same items on narrow screens: three dots that open a panel. */
export function MorePanel({ items }: { items: MoreItem[] }) {
  const panel = useRef<HTMLDialogElement>(null);
  return (
    <>
      <button
        className="more-dots"
        aria-label="Mais opções"
        aria-haspopup="dialog"
        onClick={() => panel.current?.showModal()}
      >
        <Icon name="pontos" />
      </button>
      <dialog
        ref={panel}
        className="more-panel"
        aria-labelledby="more-title"
        onClick={(event) => {
          // A click on the content has the content as its target, unless it is on the padding.
          const { left, right, top, bottom } = event.currentTarget.getBoundingClientRect();
          const { clientX: x, clientY: y, target } = event;
          const outside = x < left || x > right || y < top || y > bottom;
          if (target === event.currentTarget && outside) event.currentTarget.close();
        }}
      >
        <header>
          <h2 id="more-title">Mais</h2>
          <button className="text-button" onClick={() => panel.current?.close()}>
            Fechar
          </button>
        </header>
        <ul>
          {items.map(({ icon, label, detail, onSelect }) => (
            <li key={label}>
              <button
                onClick={() => {
                  panel.current?.close();
                  onSelect();
                }}
              >
                <Icon name={icon} />
                <span>
                  {label}
                  <small>{detail}</small>
                </span>
              </button>
            </li>
          ))}
        </ul>
      </dialog>
    </>
  );
}
