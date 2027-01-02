import {
  useEffect,
  useId,
  useImperativeHandle,
  useRef,
  useState,
  type ReactNode,
  type Ref,
} from "react";
import { motionAllowed } from "../motion";

export interface PanelHandle {
  /** Slides the panel out, and only then calls onClose and what comes next. */
  close: (next?: () => void) => void;
}

interface Props {
  ref?: Ref<PanelHandle>;
  title: string;
  onClose: () => void;
  /** With it, the content is a form. */
  onSubmit?: () => void;
  placement?: "side" | "bottom" | "center";
  /** What the server or the connection refused. What was typed stays. */
  failure?: string;
  children: ReactNode;
}

const PLACES = { side: "", bottom: " bottom-panel", center: " center-panel" };
const CLOSING = 420;

export function SidePanel(props: Props) {
  const { ref, title, onClose, onSubmit, placement = "side", failure, children } = props;
  const id = useId();
  const dialog = useRef<HTMLDialogElement>(null);
  const next = useRef<(() => void) | undefined>(undefined);
  const [shown, setShown] = useState(false);

  useEffect(() => {
    const element = dialog.current!;
    if (!element.open) element.showModal();
    const frame = requestAnimationFrame(() => setShown(true));
    return () => cancelAnimationFrame(frame);
  }, []);

  function close(then?: () => void) {
    next.current = then;
    setShown(false);
    setTimeout(() => dialog.current?.close(), motionAllowed() ? CLOSING : 0);
  }
  useImperativeHandle(ref, () => ({ close }));

  const content = (
    <>
      <header>
        <h2 id={id}>{title}</h2>
        {placement !== "center" && (
          <button type="button" className="text-button" onClick={() => close()}>
            Fechar
          </button>
        )}
      </header>
      {failure && (
        <div className="error-strip" role="alert">
          <b>Não deu para salvar</b>
          {failure}
        </div>
      )}
      {children}
    </>
  );

  return (
    <dialog
      ref={dialog}
      className={`side-panel${PLACES[placement]}${shown ? " shown" : ""}`}
      aria-labelledby={id}
      onCancel={(event) => {
        if (event.target !== event.currentTarget) return;
        event.preventDefault();
        close();
      }}
      onClose={(event) => {
        if (event.target !== event.currentTarget) return;
        onClose();
        next.current?.();
      }}
      onPointerDown={(event) => {
        if (event.target !== event.currentTarget) return;
        const box = event.currentTarget.getBoundingClientRect();
        const { clientX: x, clientY: y } = event;
        if (x < box.left || x > box.right || y < box.top || y > box.bottom) close();
      }}
    >
      {onSubmit ? (
        <form
          className="form"
          noValidate
          onSubmit={(event) => {
            event.preventDefault();
            onSubmit();
          }}
        >
          {content}
        </form>
      ) : (
        <div className="form">{content}</div>
      )}
    </dialog>
  );
}

/** Takes the person to the first field with a problem, once it is on screen. */
export function focusFirstError(form: HTMLElement | null) {
  requestAnimationFrame(() => form?.querySelector<HTMLElement>(".invalid")?.focus());
}
