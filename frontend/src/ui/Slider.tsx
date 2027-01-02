import { useLayoutEffect, useRef } from "react";

/** The colored shape behind the pressed button of a group. It slides when another is pressed. */
export function Slider({ value }: { value: string }) {
  const shape = useRef<HTMLElement>(null);

  useLayoutEffect(() => {
    const element = shape.current!;
    const group = element.parentElement!;
    const place = () => {
      const pressed = group.querySelector<HTMLElement>('[aria-pressed="true"]');
      if (!pressed) return;
      element.style.width = `${pressed.offsetWidth}px`;
      element.style.translate = `${pressed.offsetLeft}px`;
    };
    place();
    const eye = new ResizeObserver(place);
    eye.observe(group);
    return () => eye.disconnect();
  }, [value]);

  return <i ref={shape} className="slider" aria-hidden="true" />;
}
