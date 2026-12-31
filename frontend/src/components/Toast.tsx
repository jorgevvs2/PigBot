import { useEffect, useState } from "react";
import { Icon } from "./Icon";

const EVENT = "pigbot-toast";

interface Message {
  text: string;
  kind: "success" | "error";
}

export function showToast(text: string, kind: Message["kind"] = "success") {
  window.dispatchEvent(new CustomEvent<Message>(EVENT, { detail: { text, kind } }));
}

export function Toast() {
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

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), 3000);
    return () => clearTimeout(timer);
  }, [toast]);

  return (
    <div role="status">
      {toast && (
        <p key={toast.id} className={`toast ${toast.kind}`}>
          <span>
            <Icon name={toast.kind === "error" ? "alert" : "check"} />
          </span>
          {toast.text}
        </p>
      )}
    </div>
  );
}
