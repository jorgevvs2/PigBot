import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { useLocation, useNavigationType } from "react-router";
import { motionAllowed } from "../motion";
import { pageOf } from "../routes";
import { scrollToTop, stopScrolling } from "./smooth-scroll";

const LEAVING = 150;

/** Where each address of the history was scrolled to. */
const places = new Map<string, number>();

/**
 * The address whose page is on the screen. When going to another page, the one before stays for a
 * moment, to fade out. Going back is immediate and returns to the same place.
 */
export function usePageChange() {
  const location = useLocation();
  const navigation = useNavigationType();
  const [shown, setShown] = useState(location);
  const from = pageOf(shown.pathname);
  const back = navigation === "POP";
  const leaving =
    !back && from !== null && from !== pageOf(location.pathname) && motionAllowed();
  const current = leaving ? shown : location;

  if (!leaving && shown !== location) setShown(location);

  useEffect(() => {
    if (!leaving) return;
    const timer = setTimeout(() => setShown(location), LEAVING);
    return () => clearTimeout(timer);
  }, [leaving, location]);

  useEffect(() => {
    // After a reload the browser knows better.
    const release = () => (history.scrollRestoration = "auto");
    history.scrollRestoration = "manual";
    addEventListener("pagehide", release);
    return () => {
      release();
      removeEventListener("pagehide", release);
    };
  }, []);

  const last = useRef(current);
  useLayoutEffect(() => {
    const before = last.current;
    last.current = current;
    if (before === current) return;
    if (pageOf(before.pathname) !== pageOf(current.pathname)) {
      stopScrolling();
      scrollTo({ top: back ? (places.get(current.key) ?? 0) : 0, behavior: "instant" });
    } else if (!back && before.pathname === current.pathname && before.search === current.search) {
      scrollToTop();
    }
  }, [current, back]);

  useLayoutEffect(() => {
    const remember = () => places.set(current.key, scrollY);
    remember();
    addEventListener("scroll", remember, { passive: true });
    return () => removeEventListener("scroll", remember);
  }, [current.key]);

  return { shown: current, leaving };
}
