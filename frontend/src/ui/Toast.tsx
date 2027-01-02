import { useEffect, useLayoutEffect, useRef, useState } from "react";

const EVENT = "pigbot-toast";
const DURATION = 3000;

interface Message {
  text: string;
  kind: "success" | "error";
}

export function showToast(text: string, kind: Message["kind"] = "success") {
  window.dispatchEvent(new CustomEvent<Message>(EVENT, { detail: { text, kind } }));
}

export function Toast() {
  const box = useRef<HTMLDivElement>(null);
  const [toast, setToast] = useState<(Message & { id: number }) | null>(null);

  useEffect(() => {
    const onToast = (event: Event) =>
      setToast((last) => ({
        ...(event as CustomEvent<Message>).detail,
        id: (last?.id ?? 0) + 1,
      }));
    window.addEventListener(EVENT, onToast);
    return () => window.removeEventListener(EVENT, onToast);
  }, []);

  // As a popover, it is drawn above an open panel.
  useLayoutEffect(() => {
    if (!toast || !box.current?.showPopover) return;
    const element = box.current;
    if (element.matches(":popover-open")) element.hidePopover();
    element.showPopover();
  }, [toast]);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), DURATION);
    return () => clearTimeout(timer);
  }, [toast]);

  return (
    <div ref={box} className="toast-place" role="status" popover="manual">
      {toast && (
        <p key={toast.id} className={`toast ${toast.kind}`}>
          {toast.text}
        </p>
      )}
    </div>
  );
}
