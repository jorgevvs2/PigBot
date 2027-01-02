import { useEffect, useState } from "react";
import { motionAllowed } from "../motion";
import { Icon } from "../ui/Icon";
import { showsBackToTop } from "./back-to-top";

export function BackToTop() {
  const [shown, setShown] = useState(false);

  useEffect(() => {
    const phone = matchMedia("(max-width: 819px)");
    let last = scrollY;
    let goingUp = false;
    function update() {
      if (Math.abs(scrollY - last) > 2) goingUp = scrollY < last;
      last = scrollY;
      const end = document.documentElement.scrollHeight - innerHeight;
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
    scrollTo({ top: 0, behavior: motionAllowed() ? "smooth" : "instant" });
  }

  return (
    <button
      className={shown ? "back-to-top shown" : "back-to-top"}
      aria-label="Voltar ao topo"
      onClick={goUp}
    >
      <Icon name="cima" />
    </button>
  );
}
