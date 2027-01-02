import {
  createContext,
  useContext,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { motionAllowed } from "../motion";
import { opened } from "./opening";

/** True when the part is on the screen, so its numbers and charts may start. */
const Arrived = createContext(true);
export const useArrived = () => useContext(Arrived);

/** Parts that were already seen appear ready: the entrance is only for the first visit. */
const seen = new Set<string>();

interface Props {
  /** Different for each part of each page. */
  name: string;
  as?: "section" | "div" | "header";
  className?: string;
  label?: string;
  children: ReactNode;
}

/** A part of a page. What has the class "arrive" inside it comes in when it reaches the screen. */
export function Scene({ name, as: Tag = "section", className = "", label, children }: Props) {
  const ref = useRef<HTMLElement>(null);
  const [known] = useState(() => seen.has(name) || !motionAllowed());
  const [arrived, setArrived] = useState(known);

  useEffect(() => {
    if (arrived) return void seen.add(name);
    const eye = new IntersectionObserver(
      (entries) => entries.some((entry) => entry.isIntersecting) && setArrived(true),
      { rootMargin: matchMedia("(max-width: 819px)").matches ? "0px 0px -16%" : "0px 0px -3%" },
    );
    const part = ref.current!;
    let gone = false;
    void opened.then(() => !gone && eye.observe(part));
    return () => {
      gone = true;
      eye.disconnect();
    };
  }, [arrived, name]);

  useLayoutEffect(() => {
    if (!known) return;
    for (const animation of ref.current?.getAnimations({ subtree: true }) ?? []) {
      if (Number.isFinite(animation.effect?.getComputedTiming().endTime)) animation.finish();
    }
  }, [known]);

  return (
    <Tag
      ref={ref as never}
      className={`${className}${arrived ? " arrived" : ""}`}
      aria-label={label}
    >
      <Arrived value={arrived}>{children}</Arrived>
    </Tag>
  );
}
