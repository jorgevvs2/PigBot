import { useEffect, useRef, useState } from "react";
import { finishOpening, hasOpening } from "../motion/opening";
import { LOGO } from "./logo-drawing";

const ROLL = 640;
const FLIGHT = 380;

/** The pig rolls in, completes the logo, and the logo flies to its place on the page. */
export function Splash() {
  const [step, setStep] = useState<"roll" | "fly" | "over">(hasOpening ? "roll" : "over");
  const logo = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    if (step === "over") return finishOpening();
    if (step === "roll") {
      const timer = setTimeout(() => setStep("fly"), ROLL);
      return () => clearTimeout(timer);
    }
    const from = logo.current!.getBoundingClientRect();
    const place = document.querySelector(".site-header .logo svg, .login-form .logo svg");
    const to = place?.getBoundingClientRect();
    const end = to
      ? {
          transform: `translate(${to.left - from.left}px, ${to.top - from.top}px) scale(${to.width / from.width})`,
        }
      : { opacity: 0 };
    logo.current!.animate([{}, end], {
      duration: FLIGHT,
      easing: "cubic-bezier(0.5, 0, 0.15, 1)",
      fill: "forwards",
    });
    // The page starts to come in while the logo is still on its way.
    const start = setTimeout(finishOpening, 120);
    const timer = setTimeout(() => setStep("over"), FLIGHT + 20);
    return () => {
      clearTimeout(start);
      clearTimeout(timer);
    };
  }, [step]);

  if (step === "over") return null;
  return (
    <div
      className={step === "fly" ? "splash flying" : "splash"}
      aria-hidden="true"
      onPointerDown={() => setStep("over")}
    >
      <span ref={logo} dangerouslySetInnerHTML={{ __html: LOGO }} />
    </div>
  );
}
