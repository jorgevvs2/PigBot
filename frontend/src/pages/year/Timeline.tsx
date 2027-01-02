import {
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
  type KeyboardEvent,
} from "react";
import type { YearOverview } from "../../api";
import { formatReais } from "../../format";
import { Scene } from "../../motion/Scene";
import { Switch } from "../../ui/Chips";
import { timelineScale } from "./timeline-scale";
import { monthName, type YearTime } from "./year-text";

type Series = "spent" | "installments";

const SERIES: { value: Series; label: string }[] = [
  { value: "spent", label: "Tudo" },
  { value: "installments", label: "Só parcelas" },
];
const TOP = 30;
const BOTTOM = 28;

interface Props {
  overview: YearOverview;
  time: YearTime;
  /** When it opens the dark part of the page. */
  curved: boolean;
}

export function Timeline({ overview, time, curved }: Props) {
  const [series, setSeries] = useState<Series>("spent");
  const done = overview.months.filter((month) => month.state !== "forecast");
  const average = series === "spent" ? overview.average : overview.installments_average;
  const peak = done.reduce<(typeof done)[number] | null>(
    (best, month) => (Number(month[series]) > Number(best?.[series] ?? 0) ? month : best),
    null,
  );
  const text = peak
    ? `${monthName(peak.month)} foi o pico, com ${formatReais(peak[series])}. A média é ${formatReais(average)} por mês.`
    : time === "future"
      ? "Por enquanto, só o que já está comprometido com fixos e parcelas."
      : "Ainda não há gastos para mostrar.";

  return (
    <Scene
      name="year/timeline"
      className={`section night timeline-section${curved ? " curved" : ""}`}
    >
      <header className="arrive">
        <div>
          <h2>Quanto gastamos mês a mês</h2>
          <p>{text}</p>
        </div>
        <Switch
          label="O que mostrar no gráfico"
          className="switch series-switch"
          options={SERIES}
          value={series}
          onChange={setSeries}
        />
      </header>
      <Chart
        overview={overview}
        series={series}
        average={Number(average)}
        peak={peak?.month ?? null}
      />
    </Scene>
  );
}

interface ChartProps {
  overview: YearOverview;
  series: Series;
  average: number;
  peak: string | null;
}

function Chart({ overview, series, average, peak }: ChartProps) {
  const box = useRef<HTMLDivElement>(null);
  const tip = useRef<HTMLDivElement>(null);
  const [{ width, height }, setSize] = useState({ width: 0, height: 0 });
  const [pointed, setPointed] = useState<number | null>(null);
  const { months, today } = overview;

  useLayoutEffect(() => {
    const element = box.current!;
    const measure = () =>
      setSize({ width: element.clientWidth, height: element.clientHeight });
    measure();
    const eye = new ResizeObserver(measure);
    eye.observe(element);
    return () => eye.disconnect();
  }, []);

  const small = width < 700;
  const [left, right] = small ? [44, 16] : [54, 34];
  const values = months.map((month) => Number(month[series]));
  const { top, step } = timelineScale(values, series === "installments");
  const floor = height - BOTTOM;
  const x = (i: number) => left + ((width - left - right) * i) / (months.length - 1);
  const y = (value: number) => floor - ((floor - TOP) * value) / top;

  const doneCount = months.filter((month) => month.state !== "forecast").length;
  const current = months.findIndex((month) => month.state === "current");
  const pathOfMonths = (from: number, to: number) =>
    values
      .slice(from, to)
      .map(
        (value, i) => `${i ? "L" : "M"}${x(from + i).toFixed(1)} ${y(value).toFixed(1)}`,
      )
      .join("");
  const done = pathOfMonths(0, doneCount);
  const highest = months.findIndex(({ month }) => month === peak);

  // The tip stays on the side that has room for it.
  useLayoutEffect(() => {
    const element = tip.current;
    if (!element || pointed === null) return;
    const after = x(pointed) + 16;
    const fits = after + element.offsetWidth <= width;
    const side = fits ? after : x(pointed) - element.offsetWidth - 16;
    const middle = y(values[pointed]!) - element.offsetHeight / 2;
    const lowest = floor - element.offsetHeight;
    element.style.translate = `${Math.max(0, side)}px ${Math.max(0, Math.min(middle, lowest))}px`;
  });

  function point(clientX: number) {
    const along = clientX - box.current!.getBoundingClientRect().left - left;
    const i = Math.round((along / (width - left - right)) * (months.length - 1));
    setPointed(Math.max(0, Math.min(months.length - 1, i)));
  }
  function onKeyDown(event: KeyboardEvent) {
    const move = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (event.key === "Escape") setPointed(null);
    if (!move) return;
    event.preventDefault();
    const from = pointed ?? Math.max(0, doneCount - 1);
    setPointed(Math.max(0, Math.min(months.length - 1, from + move)));
  }

  function noteOf(i: number): string {
    if (i >= doneCount) return "já comprometido";
    if (i === current) return `até o dia ${Number(today.slice(8))}`;
    const difference = Math.round(values[i]! - average);
    if (Math.abs(difference) < 5) return "na média";
    const side = difference > 0 ? "acima" : "abaixo";
    return `${formatReais(Math.abs(difference).toFixed(2))} ${side} da média`;
  }
  const amountOnAxis = (value: number) =>
    small && value >= 1000
      ? `${(value / 1000).toLocaleString("pt-BR")} mil`
      : value.toLocaleString("pt-BR");

  return (
    <div
      ref={box}
      className="timeline arrive i1"
      tabIndex={0}
      role="group"
      aria-label="Linha do tempo dos gastos. Use as setas para andar pelos meses."
      onPointerMove={(event) => point(event.clientX)}
      onPointerDown={(event) => point(event.clientX)}
      onPointerLeave={(event) => event.pointerType === "mouse" && setPointed(null)}
      onBlur={() => setPointed(null)}
      onKeyDown={onKeyDown}
    >
      {width > 0 && (
        <svg
          key={series}
          viewBox={`0 0 ${width} ${height}`}
          width={width}
          height={height}
          role="img"
          aria-label={months
            .map((month) => `${monthName(month.month)} ${formatReais(month[series])}`)
            .join(", ")}
        >
          {Array.from({ length: top / step + 1 }, (_, i) => i * step).map((value) => (
            <g key={value}>
              <line
                className="grid-line"
                x1={left}
                x2={width - right}
                y1={y(value)}
                y2={y(value)}
              />
              <text className="axis-amount" x={left - 10} y={y(value) + 4}>
                {amountOnAxis(value)}
              </text>
            </g>
          ))}
          {doneCount > 1 && (
            <path
              className="line-area"
              d={`${done}L${x(doneCount - 1)} ${y(0)}L${x(0)} ${y(0)}Z`}
            />
          )}
          {average > 0 && (
            <line
              className="average-line"
              x1={left}
              x2={width - right}
              y1={y(average)}
              y2={y(average)}
            />
          )}
          {doneCount < months.length && (
            <path
              className="line-forecast"
              d={pathOfMonths(Math.max(0, doneCount - 1), months.length)}
            />
          )}
          <path className="line-done" pathLength="1" d={done} />
          <line
            className={pointed === null ? "cursor-line" : "cursor-line visible"}
            x1={x(pointed ?? 0)}
            x2={x(pointed ?? 0)}
            y1={TOP - 10}
            y2={floor}
          />
          {months.map(({ month }, i) => (
            <g key={month}>
              <circle
                className={`${i >= doneCount ? "dot-forecast" : ""}${i === pointed ? " chosen" : ""}`}
                style={{ "--i": i } as CSSProperties}
                cx={x(i)}
                cy={y(values[i]!)}
                r={i === current ? 6 : 4.5}
              />
              <text className="axis-month" x={x(i)} y={height - 6}>
                {monthName(month).slice(0, small ? 1 : 3)}
              </text>
            </g>
          ))}
          {highest >= 0 && (
            <text className="field-label" x={x(highest)} y={y(values[highest]!) - 13}>
              {formatReais(months[highest]![series])}
            </text>
          )}
          {current >= 0 && current !== highest && (
            <text
              className="field-label label-today"
              x={current === 0 ? x(0) + 60 : x(current) - 2}
              y={y(values[current]!) + 25}
            >
              {small ? "Hoje" : "Até hoje"}
            </text>
          )}
        </svg>
      )}
      <div ref={tip} className="timeline-tip" role="status" hidden={pointed === null}>
        {pointed !== null && (
          <>
            <b>{monthName(months[pointed]!.month)}</b>
            <strong>{formatReais(months[pointed]![series])}</strong>
            <span>{noteOf(pointed)}</span>
          </>
        )}
      </div>
    </div>
  );
}
