const PATHS = {
  month: "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4",
  repeat: "M4 11V9a3 3 0 0 1 3-3h12M16 3l3 3-3 3M20 13v2a3 3 0 0 1-3 3H5M8 21l-3-3 3-3",
  year: "M4 20h16M7 16v-5M12 16V5M17 16V8",
  goal: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z",
  wallet: "M4 7h14a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2zM4 7a2 2 0 0 1 2-2h10v2M20 12h-4v3h4",
  in: "M17 7L7 17M7 9v8h8",
  out: "M7 17L17 7M9 7h8v8",
  left: "M15 5l-7 7 7 7",
  right: "M9 5l7 7-7 7",
  upload: "M12 15V4M7.5 8.5L12 4l4.5 4.5M4 15v4h16v-4",
  download: "M12 4v11M7.5 10.5L12 15l4.5-4.5M4 15v4h16v-4",
  plus: "M12 5v14M5 12h14",
  check: "M5 12.5l4.5 4.5L19 7.5",
  alert: "M12 6v7M12 17.5v.01",
  pause: "M8 5v14M16 5v14",
  play: "M8 5l11 7-11 7z",
  clock: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7v5l3.5 2",
  edit: "M4 20l1-4L16 5l3 3L8 19zM14 7l3 3",
  card: "M3 6h18v12H3zM3 10h18",
  home: "M4 11l8-7 8 7M6 10v10h12V10",
  list: "M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01",
  trend: "M4 16l5-5 4 4 7-8M15 7h5v5",
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({ name }: { name: IconName }) {
  return (
    <svg className="icon" viewBox="0 0 24 24" aria-hidden="true">
      <path d={PATHS[name]} />
    </svg>
  );
}
