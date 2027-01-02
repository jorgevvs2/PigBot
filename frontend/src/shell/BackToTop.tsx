import { useEffect, useRef, useState } from "react";
import { scrollToTop } from "../motion/smooth-scroll";
import { Icon } from "../ui/Icon";
import { showsBackToTop } from "./back-to-top";

export function BackToTop() {
  const [shown, setShown] = useState(false);
  const button = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const phone = matchMedia("(max-width: 819px)");
    let last = scrollY;
    let goingUp = false;
    function update() {
      if (Math.abs(scrollY - last) > 2) goingUp = scrollY < last;
      last = scrollY;
      const end = document.documentElement.scrollHeight - innerHeight;
      const read = end > 0 ? Math.min(100, Math.max(0, (scrollY / end) * 100)) : 0;
      button.current!.style.setProperty("--read", String(read));
      setShown(
        showsBackToTop({ y: scrollY, end, height: innerHeight, phone: phone.matches, goingUp }),
      );
    }
    update();
    addEventListener("scroll", update, { passive: true });
    addEventListener("resize", update);
    return () => {
      removeEventListener("scroll", update);
      removeEventListener("resize", update);
    };
  }, []);

  function goUp() {
    // The button is about to disappear, and the focus cannot go with it.
    document.querySelector("main")?.focus({ preventScroll: true });
    scrollToTop();
  }

  return (
    <button
      ref={button}
      className={shown ? "back-to-top shown" : "back-to-top"}
      aria-label="Voltar ao topo"
      onClick={goUp}
    >
      <svg className="ring" viewBox="0 0 60 60" aria-hidden="true">
        <circle cx="30" cy="30" r="27" />
        <circle className="read" cx="30" cy="30" r="27" pathLength="100" />
      </svg>
      <span className="arrows">
        <Icon name="cima" />
        <Icon name="cima" />
      </span>
    </button>
  );
}
