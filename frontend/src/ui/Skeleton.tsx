import { useEffect, useState, type CSSProperties } from "react";
import { useLocation } from "react-router";
import { pageOf, type Page } from "../routes";

const WAIT = 300;

/** Width in parts of the row, height in px, and the shape when it is not a rounded block. */
type Block = [width: number, height: number, shape?: "line" | "pill" | "window"];
type Row = Block[];

/** The blue band at the top of each page, and what comes below it. */
const SHAPES: Record<Page, { band: Row[]; body: Row[] }> = {
  "": {
    band: [
      [[1, 60, "pill"]],
      [
        [3, 250],
        [1, 250, "window"],
      ],
    ],
    body: [
      [
        [57, 300],
        [28, 300],
        [34, 300],
      ],
    ],
  },
  movimentacoes: {
    band: [
      [
        [1, 28, "line"],
        [4, 0],
      ],
      [
        [1, 70],
        [1, 70],
        [1, 70],
      ],
      [
        [1, 40, "pill"],
        [3, 40, "pill"],
      ],
    ],
    body: [
      [
        [9, 400],
        [5, 400],
      ],
    ],
  },
  cartoes: {
    band: [
      [
        [2, 340],
        [1, 480],
      ],
    ],
    body: [
      [
        [1, 250],
        [1, 250],
      ],
    ],
  },
  metas: {
    band: [
      [
        [1, 317, "window"],
        [3, 317],
      ],
    ],
    body: [
      [
        [2, 250],
        [1, 210],
      ],
    ],
  },
  ano: {
    band: [
      [
        [1, 28, "line"],
        [3, 50],
      ],
      [
        [1, 103],
        [1, 103],
        [1, 103],
        [1, 103],
        [1, 103],
      ],
    ],
    body: [
      [
        [1, 258],
        [1, 258],
        [1, 258],
      ],
      [
        [5, 355],
        [2, 355],
      ],
    ],
  },
};

const styleOf = ([width, height, shape]: Block): CSSProperties =>
  shape === "window" ? { height } : { flexGrow: width, height };

function rows(list: Row[]) {
  return list.map((row, index) => (
    <div className="skeleton-row" key={index}>
      {row.map((block, place) => (
        <i key={place} className={block[2]} style={styleOf(block)} />
      ))}
    </div>
  ));
}

/** Blocks in the shape of the page. When the data arrives fast, nothing flashes. */
export function Skeleton() {
  const page = pageOf(useLocation().pathname) ?? "";
  const [late, setLate] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setLate(true), WAIT);
    return () => clearTimeout(timer);
  }, []);

  if (!late) return <div className="page" />;
  const { band, body } = SHAPES[page];
  return (
    <div className="page skeleton" role="status" aria-label="Carregando">
      <div className="band">{rows(band)}</div>
      <div className="section">{rows(body)}</div>
    </div>
  );
}
