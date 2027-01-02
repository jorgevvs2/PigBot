import type { Mood } from "./moods";

/** Everything that moves. Each one follows its target like a spring: [stiffness, damping]. */
export const SPRINGS = {
  y: [90, 11],
  rot: [80, 10],
  sq: [220, 13],
  cx: [90, 13],
  cy: [90, 12],
  cr: [75, 10],
  oE: [120, 8],
  oD: [120, 8],
  bE: [85, 10],
  bD: [85, 10],
  fx: [130, 17],
  fy: [130, 17],
  ft: [90, 13],
  foc: [200, 10],
  ex: [200, 18],
  ey: [260, 22],
  pE: [420, 30],
  pD: [420, 30],
} as const;

export type Channel = keyof typeof SPRINGS;
export type Pose = Record<Channel, number>;
export type FaceName = "calm" | "happy" | "neutral" | "sad" | "scared" | "green" | "money";

export const REST: Pose = {
  y: 0,
  rot: 0,
  sq: 0,
  cx: 0,
  cy: 0,
  cr: 0,
  oE: 0,
  oD: 0,
  bE: 0,
  bD: 0,
  fx: 0,
  fy: 0,
  ft: 0,
  foc: 1,
  ex: 1,
  ey: 1,
  pE: 1,
  pD: 1,
};

/** How long the coin takes to fall, in seconds. */
export const FALL = 1.05;

const wave = (t: number, period: number, phase = 0) => Math.sin((t / period + phase) * 2 * Math.PI);

const happy = (t: number): Partial<Pose> => ({
  y: -30 - 30 * Math.abs(wave(t, 1.3)),
  sq: 0.03 * wave(t, 0.65, 0.25),
  rot: 2.2 * wave(t, 1.3),
  cr: 4 * wave(t, 1.3, -0.06),
  oE: 5 + 5 * wave(t, 0.65),
  oD: 5 + 5 * wave(t, 0.65),
  bE: 36 + 22 * wave(t, 0.65),
  bD: 36 + 22 * wave(t, 0.65),
  fy: -6,
  ey: 1 + 0.1 * wave(t, 0.65),
  foc: 1.03,
});

export const MOODS: Record<Mood | "full", (t: number) => Partial<Pose>> = {
  calm: (t) => ({
    y: -14 * wave(t, 3.4),
    sq: 0.008 * wave(t, 3.4, 0.25),
    cr: 1.3 * wave(t, 6.8),
    cy: -5 * wave(t, 3.4, -0.08),
    oE: 2 * wave(t, 3.4, 0.1),
    oD: 2 * wave(t, 3.4, 0.1),
    bE: 6 + 5 * wave(t, 3.4, -0.12),
    bD: 6 + 5 * wave(t, 3.4, -0.12),
    fx: t % 7 > 4.6 && t % 7 < 5.9 ? (t % 14 > 7 ? 34 : -34) : 0,
  }),
  happy,
  full: (t) => ({ ...happy(t), ex: 1 + 0.07 * wave(t, 0.65), ey: 1 + 0.07 * wave(t, 0.65) }),
  // Stiff, and the head turns in robot steps.
  neutral: (t) => {
    const k = [0, -4, -4, 0, 4, 4][Math.floor(t / 1.1) % 6]!;
    return { y: -3 * wave(t, 5), cr: k, fx: k * 6, oE: -1, oD: -1, bE: 1, bD: 1 };
  },
  // A sigh: goes up slowly and drops.
  sad: (t) => {
    const c = (t % 4.6) / 4.6;
    const s = c < 0.35 ? Math.sin(((c / 0.35) * Math.PI) / 2) : Math.max(0, 1 - (c - 0.35) / 0.2);
    return {
      y: 18 - 20 * s,
      sq: -0.035 + 0.045 * s,
      cr: -4 + 1.5 * wave(t, 9.2),
      cy: 16 - 10 * s,
      oE: -7 + 2 * s,
      oD: -7 + 2 * s,
      bE: -1,
      bD: -1,
      fx: 8 * wave(t, 9.2),
      foc: 1 - 0.03 * s,
    };
  },
  scared: (t) => ({
    y: -16 + 5 * wave(t, 0.13),
    rot: 3.5 * wave(t, 1.7),
    cr: 6 * wave(t, 1.7, 0.2),
    cx: 10 * wave(t, 1.7, 0.2),
    sq: 0.015,
    oE: 9 + 3 * wave(t, 0.17),
    oD: 9 + 3 * wave(t, 0.17),
    bE: 48 + 10 * wave(t, 0.21),
    bD: 48 + 10 * wave(t, 0.21, 0.5),
    foc: 0.94 + 0.03 * wave(t, 0.5),
    ex: 1 + 0.06 * wave(t, 0.9),
    ey: 1 + 0.06 * wave(t, 0.9),
  }),
};

export type Gesture =
  "lose" | "sneeze" | "tickle" | "ear" | "wave" | "celebrate" | "wait" | "receive" | "touch";

interface Move {
  seconds: number;
  /** "keep" stays with the face of the mood. Without it, the face is the happy one. */
  face?: "keep" | ((t: number, full: boolean) => FaceName);
  /** side: -1 for the left ear, 1 for the right one. */
  pose: (t: number, side: number) => Partial<Pose>;
}

export const GESTURES: Record<Gesture, Move> = {
  // Money left: droops for a moment.
  lose: {
    seconds: 1.9,
    face: () => "sad",
    pose: (t) => ({
      y: t < 0.25 ? -30 : 34,
      sq: t < 0.25 ? 0.03 : -0.05,
      cy: t < 0.25 ? -10 : 26,
      cr: -4,
      oE: -8,
      oD: -8,
      bE: 0,
      bD: 0,
      fy: 8,
    }),
  },
  // The snout itches, the head shakes and then the sneeze.
  sneeze: {
    seconds: 2,
    face: "keep",
    pose: (t) => {
      if (t < 0.85)
        return {
          cy: -10 - 26 * t,
          cr: t > 0.25 ? 5 * wave(t, 0.15) : 0,
          fy: -14,
          fx: t > 0.25 ? 10 * wave(t, 0.15) : 0,
          foc: 1 + 0.16 * t + 0.05 * wave(t, 0.11),
          ey: 1 - 0.75 * t,
          oE: -3,
          oD: -3,
          bE: 10,
          bD: 10,
          sq: 0.03 * t,
        };
      if (t < 1.1)
        return {
          y: 16,
          cy: 62,
          sq: -0.13,
          foc: 1.38,
          ey: 0.05,
          oE: 16,
          oD: 16,
          bE: 46,
          bD: 46,
          fy: 26,
        };
      return { cr: t < 1.6 ? 4 * wave(t, 0.2) : 0, foc: 1, ey: t < 1.3 ? 0.3 : 1, bE: 8, bD: 8 };
    },
  },
  tickle: {
    seconds: 1.5,
    pose: (t) => ({
      y: -8,
      rot: 4 * wave(t, 0.3),
      cr: -6 * wave(t, 0.3),
      sq: 0.03 * wave(t, 0.15),
      oE: 6 * wave(t, 0.15),
      oD: 6 * wave(t, 0.15, 0.5),
      bE: 26 + 10 * wave(t, 0.15),
      bD: 26 + 10 * wave(t, 0.15, 0.5),
      foc: 1.06,
    }),
  },
  ear: {
    seconds: 0.9,
    face: "keep",
    pose: (t, side) => ({
      cr: side * (t < 0.5 ? -5 : 0),
      [side < 0 ? "oE" : "oD"]: t < 0.6 ? 14 * wave(t, 0.16) : 0,
      ey: t < 0.25 ? 0.5 : 1,
    }),
  },
  wave: {
    seconds: 2.7,
    pose: (t) => ({
      y: -12,
      rot: -1.5,
      cr: 5,
      cx: 8,
      oE: 5,
      oD: 7,
      bE: 10,
      bD: t > 2.3 ? 10 : 146 + 28 * wave(t, 0.52),
      fx: 8,
      fy: -6,
    }),
  },
  celebrate: {
    seconds: 3.2,
    face: (_, full) => (full ? "money" : "happy"),
    pose: (t) => {
      const c = (t % 0.8) / 0.8;
      const up = c > 0.22;
      const done = t > 2.9;
      return {
        y: done ? 0 : up ? -250 * Math.sin(((c - 0.22) / 0.78) * Math.PI) : 14,
        sq: done ? 0 : up ? 0.05 : -0.1,
        rot: up ? 4 * (Math.floor(t / 0.8) % 2 ? 1 : -1) : 0,
        oE: up ? 9 : -7,
        oD: up ? 9 : -7,
        bE: 158 + 16 * wave(t, 0.4),
        bD: 158 + 16 * wave(t, 0.4),
        cy: -8,
        fy: -8,
        ey: up ? 1.12 : 0.9,
        foc: 1.06,
      };
    },
  },
  // Looks up and waits for the coin, still with the face of the mood.
  wait: {
    seconds: FALL + 0.1,
    face: "keep",
    pose: (t) => ({
      y: 6,
      sq: -0.02,
      cr: 2 * wave(t, 0.7),
      cy: -8,
      oE: 6,
      oD: 6,
      bE: 54 + 8 * wave(t, 0.35),
      bD: 54 + 8 * wave(t, 0.35),
      fy: -44,
      foc: 1.04,
    }),
  },
  // Green goes up the visor, and then the eyes become money signs.
  receive: {
    seconds: 3.6,
    face: (t) => (t < 1.1 ? "green" : "money"),
    pose: (t) => {
      const first = t > 0.2 && t < 1.1;
      const second = t > 1.3 && t < 1.98;
      const money = t > 1.1;
      const arms = t < 0.16 ? 20 : (money ? 150 : 128) + 18 * wave(t, 0.42);
      return {
        y:
          t < 0.2
            ? 34
            : first
              ? -150 * Math.sin(((t - 0.2) / 0.9) * Math.PI)
              : second
                ? -90 * Math.sin(((t - 1.3) / 0.68) * Math.PI)
                : 0,
        sq: t < 0.16 ? -0.2 : first || second ? 0.04 : t > 1.13 && t < 1.3 ? -0.07 : 0,
        cy: t < 0.14 ? 46 : -4,
        cr: t > 0.2 ? 5 * wave(t, 0.9) : 0,
        oE: t < 0.16 ? -12 : 9,
        oD: t < 0.16 ? -12 : 9,
        bE: arms,
        bD: arms,
        fy: t < 0.16 ? 20 : -6,
        foc: t < 0.2 ? 1.2 : 1.05,
        ex: money ? 1 + 0.07 * wave(t, 0.5) : 1,
        ey: t < 0.16 ? 0.7 : money ? 1 + 0.07 * wave(t, 0.5) : 1.08,
      };
    },
  },
  touch: {
    seconds: 1.1,
    pose: (t) => ({
      sq: t < 0.13 ? -0.15 : 0.02,
      cy: t < 0.13 ? 26 : 0,
      oE: t < 0.13 ? -10 : 8,
      oD: t < 0.13 ? -10 : 8,
      bE: 24,
      bD: 24,
      foc: t < 0.25 ? 1.25 : 1,
    }),
  },
};
