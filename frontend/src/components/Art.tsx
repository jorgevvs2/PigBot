interface Props {
  className?: string;
}

function starPoints(points: number, inner: number): string {
  return Array.from({ length: points * 2 }, (_, i) => {
    const radius = i % 2 ? inner : 46;
    const angle = (i * Math.PI) / points;
    return `${(50 + radius * Math.sin(angle)).toFixed(1)},${(50 - radius * Math.cos(angle)).toFixed(1)}`;
  }).join(" ");
}

const BURST = starPoints(16, 34);
const SPARK = starPoints(10, 18);
const PETALS = Array.from({ length: 10 }, (_, i) => i * 36);

export function Burst({ className }: Props) {
  return (
    <svg className={className} viewBox="0 0 100 100" aria-hidden="true">
      <polygon
        points={BURST}
        fill="currentColor"
        stroke="currentColor"
        strokeWidth="4"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function Spark({ className }: Props) {
  return (
    <svg className={className} viewBox="0 0 100 100" aria-hidden="true">
      <polygon points={SPARK} fill="currentColor" />
    </svg>
  );
}

export function Flower({ className }: Props) {
  return (
    <svg className={className} viewBox="0 0 100 100" aria-hidden="true">
      <g fill="none" stroke="currentColor" strokeWidth="15" strokeLinecap="round">
        {PETALS.map((angle) => (
          <path key={angle} d="M50 50V12" transform={`rotate(${angle} 50 50)`} />
        ))}
      </g>
    </svg>
  );
}

export function Wave({ className }: Props) {
  return (
    <svg className={className} viewBox="0 0 1000 200" preserveAspectRatio="none" aria-hidden="true">
      <path d="M0 45C150-15 260 15 370 85S600 185 740 95 920 5 1000 12V200H0z" fill="currentColor" />
    </svg>
  );
}
