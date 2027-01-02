interface Scroll {
  y: number;
  /** The last position that the page can be scrolled to. */
  end: number;
  height: number;
  phone: boolean;
  goingUp: boolean;
}

/** On the phone it stays out of the way while the person reads down the page. */
export function showsBackToTop({ y, end, height, phone, goingUp }: Scroll): boolean {
  if (phone) return y > height * 0.6 && (goingUp || y > end - 60);
  return y > Math.min(Math.max(end * 0.5, 120), height * 0.6);
}
