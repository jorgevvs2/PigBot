import { motionAllowed } from "../motion";
import { animate } from "../motion/animate";

export interface Turn {
  rx: number;
  ry: number;
  rz: number;
  z: number;
}

/** How the cards of the design rest. */
export const RESTING: Turn = { rx: 16, ry: -20, rz: 3, z: 0 };
const KEYS = ["rx", "ry", "rz", "z"] as const;
const SHINE_OUT = -70;

/** The springs that turn one card. They only run while it moves. */
export class Tilt {
  turn: Turn = { ...RESTING };
  private speed: Turn = { rx: 0, ry: 0, rz: 0, z: 0 };
  private target: Turn = { ...RESTING };
  private shine = SHINE_OUT;
  private shineTarget = SHINE_OUT;
  private frame = 0;
  private last = 0;
  private stopShine = () => {};

  constructor(private element: HTMLElement) {
    this.draw();
  }

  /** Puts it in a position right away. */
  place(turn: Partial<Turn>) {
    Object.assign(this.turn, turn);
    this.speed = { rx: 0, ry: 0, rz: 0, z: 0 };
    this.draw();
  }

  /** Goes to a position, by default the resting one. */
  aim(turn: Turn = RESTING, shine = SHINE_OUT) {
    this.target = { ...turn };
    this.shineTarget = shine;
    if (!motionAllowed()) {
      this.place(this.target);
      return;
    }
    if (this.frame) return;
    this.last = 0;
    this.frame = requestAnimationFrame(this.tick);
  }

  /** A light crosses the card. */
  flash(delay = 0) {
    if (!motionAllowed()) return;
    this.stopShine();
    this.stopShine = animate(
      900,
      (x) => {
        this.shine = this.shineTarget = x === 1 ? SHINE_OUT : SHINE_OUT + 150 * x;
        this.draw();
      },
      { delay },
    );
  }

  stop() {
    cancelAnimationFrame(this.frame);
    this.frame = 0;
    this.stopShine();
  }

  private tick = (now: number) => {
    const seconds = this.last ? Math.min(0.1, (now - this.last) / 1000) : 1 / 60;
    this.last = now;
    const steps = Math.max(1, Math.ceil(seconds / 0.008));
    const d = seconds / steps;
    let still = Math.abs(this.shineTarget - this.shine) < 0.2;
    for (const key of KEYS) {
      for (let i = 0; i < steps; i++) {
        this.speed[key] += ((this.target[key] - this.turn[key]) * 120 - this.speed[key] * 13) * d;
        this.turn[key] += this.speed[key] * d;
      }
      const moving = Math.abs(this.speed[key]) > 0.02;
      if (moving || Math.abs(this.target[key] - this.turn[key]) > 0.02) still = false;
    }
    this.shine += (this.shineTarget - this.shine) * Math.min(1, seconds * 9);
    this.draw();
    this.frame = still ? 0 : requestAnimationFrame(this.tick);
  };

  private draw() {
    const { style } = this.element;
    for (const key of KEYS) style.setProperty(`--${key}`, this.turn[key].toFixed(2));
    style.setProperty("--br", this.shine.toFixed(1));
  }
}
