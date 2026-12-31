import { useEffect, useState } from "react";
import { introPending, markIntroSeen } from "../motion";
import { Burst, Flower, Spark, Wave } from "./Art";

const DURATION = 2100;

export function Splash() {
  const [open, setOpen] = useState(introPending);
  useEffect(() => {
    if (!open) return;
    markIntroSeen();
    const timer = setTimeout(() => setOpen(false), DURATION);
    return () => clearTimeout(timer);
  }, [open]);

  if (!open) return null;
  return (
    <div className="splash" role="status" aria-label="Abrindo o Pig Bot">
      <Wave className="splash-wave" />
      <Flower className="splash-art splash-flower" />
      <Burst className="splash-art splash-cream" />
      <Spark className="splash-art splash-star" />
      <Flower className="splash-art splash-rosette" />
      <span className="splash-logo">
        Pig Bot
        <Spark />
      </span>
      <button onClick={() => setOpen(false)}>Pular abertura</button>
    </div>
  );
}
