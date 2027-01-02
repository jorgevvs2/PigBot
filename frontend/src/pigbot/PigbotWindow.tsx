import { useEffect, useImperativeHandle, useLayoutEffect, useRef, type Ref } from "react";
import drawing from "../assets/pigbot/ceu-da-janela.svg?raw";
import { MOTION_CHANGED, motionAllowed } from "../motion";
import { animate, linear } from "../motion/animate";
import { createPig, type Pig } from "./engine";
import type { Mood } from "./moods";

export interface PigbotHandle {
  play: (gesture: "wave" | "lose" | "celebrate") => void;
  /** Resolves when the coin gets to Pigbot, or right away when nothing is moving. */
  dropCoin: () => Promise<void>;
}

interface Props {
  ref?: Ref<PigbotHandle>;
  mood?: Mood;
  /** How much of the goal is saved, from 0 to 100. Shows on the belly and decides the mood. */
  gauge?: number;
}

const SKY = [...drawing.matchAll(/<path d="([^"]+)" fill="([^"]+)" fill-opacity="([^"]+)"/g)].map(
  ([, d, fill, opacity]) => ({ d, fill, opacity }),
);
const STARS = 5;
const BETWEEN_SHOOTING_STARS = 6.5;

export function PigbotWindow({ ref, mood = "calm", gauge }: Props) {
  const frame = useRef<HTMLDivElement>(null);
  const stage = useRef<HTMLDivElement>(null);
  const sky = useRef<SVGSVGElement>(null);
  const shooting = useRef<HTMLElement>(null);
  const pig = useRef<Pig | null>(null);
  const moving = useRef(false);
  const first = useRef({ mood, gauge });

  useLayoutEffect(() => {
    const one = createPig(stage.current!, first.current.mood, first.current.gauge);
    pig.current = one;
    let visible = false;
    let last = 0;
    let request = 0;
    let sinceStar = 3;
    let stopStar = () => {};
    const pointer = [0, 0] as [number, number];
    const shift = [0, 0] as [number, number];

    function shootStar() {
      sinceStar = 0;
      const width = frame.current!.clientWidth;
      const star = shooting.current!.style;
      stopStar = animate(
        1300,
        (x) => {
          star.opacity = String(x < 0.12 ? x / 0.12 : x > 0.7 ? (1 - x) / 0.3 : 1);
          star.transform = `translate(${width * (1.05 - 1.5 * x)}px,${width * (0.06 + 0.42 * x)}px) rotate(-17deg)`;
        },
        { ease: linear },
      );
    }

    function tick(now: number) {
      const seconds = last ? (now - last) / 1000 : 0;
      last = now;
      shift[0] += (pointer[0] - shift[0]) * Math.min(1, seconds * 4);
      shift[1] += (pointer[1] - shift[1]) * Math.min(1, seconds * 4);
      sky.current!.style.transform = `translate(${-shift[0] * 12}px,${-shift[1] * 9}px)`;
      sinceStar += seconds;
      if (sinceStar > BETWEEN_SHOOTING_STARS) shootStar();
      one.advance(seconds);
      request = requestAnimationFrame(tick);
    }

    function update() {
      const allowed = motionAllowed();
      const move = allowed && visible && !document.hidden;
      if (!allowed) one.settle();
      if (move === moving.current) return;
      moving.current = move;
      cancelAnimationFrame(request);
      if (!move) return one.landCoins();
      last = 0;
      request = requestAnimationFrame(tick);
    }
    function follow(event: PointerEvent) {
      pointer[0] = event.clientX / innerWidth - 0.5;
      pointer[1] = event.clientY / innerHeight - 0.5;
      if (moving.current) one.look(event);
    }

    const eye = new IntersectionObserver((entries) => {
      visible = entries.at(-1)!.isIntersecting;
      update();
    });
    eye.observe(frame.current!);
    update();
    const reduced = matchMedia("(prefers-reduced-motion: reduce)");
    reduced.addEventListener("change", update);
    addEventListener(MOTION_CHANGED, update);
    document.addEventListener("visibilitychange", update);
    addEventListener("pointermove", follow);
    addEventListener("pointerdown", follow);
    const later = setTimeout(one.loadFaces, 1500);
    return () => {
      moving.current = false;
      pig.current = null;
      clearTimeout(later);
      cancelAnimationFrame(request);
      stopStar();
      one.landCoins();
      eye.disconnect();
      reduced.removeEventListener("change", update);
      removeEventListener(MOTION_CHANGED, update);
      document.removeEventListener("visibilitychange", update);
      removeEventListener("pointermove", follow);
      removeEventListener("pointerdown", follow);
    };
  }, []);

  useEffect(() => {
    if (gauge === undefined) pig.current?.setMood(mood);
    else pig.current?.setGauge(gauge);
    if (!motionAllowed()) pig.current?.settle();
  }, [mood, gauge]);

  useImperativeHandle(ref, () => ({
    play: (gesture) => {
      if (moving.current) pig.current?.play(gesture);
    },
    dropCoin: () =>
      new Promise((resolve) => {
        if (moving.current && pig.current) pig.current.dropCoin(resolve);
        else resolve();
      }),
  }));

  return (
    <div ref={frame} className="pigbot-window">
      <div className="pigbot-glass">
        <svg
          ref={sky}
          className="pigbot-sky"
          viewBox="0 0 284 310"
          preserveAspectRatio="xMidYMid slice"
          aria-hidden="true"
        >
          {SKY.map(({ d, fill, opacity }, index) => (
            <path
              key={d}
              d={d}
              fill={fill}
              fillOpacity={opacity}
              className={index >= SKY.length - STARS ? "star" : undefined}
            />
          ))}
        </svg>
        <i ref={shooting} className="shooting-star" />
        <div ref={stage} className="pigbot-stage" />
        <svg className="pigbot-float" viewBox="0 0 96 32" aria-hidden="true">
          <path d="M3 4q45 9 90 0" />
          <path d="M18 16q30 6 60 0" />
          <path d="M33 27q15 4 30 0" />
        </svg>
      </div>
      <i className="pigbot-frame" />
      <button
        type="button"
        aria-label="Pigbot, o porquinho-robô. Toque para ele reagir."
        onClick={(event) => {
          if (moving.current) pig.current?.touch(event.nativeEvent);
        }}
      />
    </div>
  );
}
