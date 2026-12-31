const MOODS = [
  { label: "Alerta", eyes: "wide", mouth: "M50 76q10-9 20 0" },
  { label: "Preocupado", eyes: "open", mouth: "M51 75q9-6 18 0" },
  { label: "Neutro", eyes: "open", mouth: "M52 73h16" },
  { label: "Sorriso", eyes: "open", mouth: "M51 71q4.5 5 9 0q4.5 5 9 0" },
  { label: "Feliz", eyes: "happy", mouth: "M50 71q5 7 10 0q5 7 10 0" },
  { label: "Radiante", eyes: "happy", mouth: "M49 71h22q-2 13-11 13t-11-13z" },
] as const;

/** Same ranges as the mood meter in the couple's spreadsheet. */
export function moodLevel(balance: number): number {
  if (balance <= -1000) return 0;
  if (balance < 0) return 1;
  if (balance === 0) return 2;
  if (balance < 500) return 3;
  return balance < 1500 ? 4 : 5;
}

export function moodName(balance: number): string {
  return MOODS[moodLevel(balance)]!.label;
}

export function Cat({ balance }: { balance: number }) {
  const level = moodLevel(balance);
  const mood = MOODS[level]!;
  const line = { fill: "none", stroke: "#242124", strokeWidth: 3, strokeLinecap: "round" } as const;
  return (
    <svg className="cat" viewBox="0 0 120 108" role="img" aria-label={`Humor do saldo: ${mood.label}`}>
      <path
        d="M18 14q1-7 8-3l20 13q14-3 28 0l20-13q7-4 8 3l4 42c0 28-20 44-46 44S14 84 14 56z"
        fill="#fff"
        stroke="#242124"
        strokeWidth="3"
        strokeLinejoin="round"
      />
      <path d="M25 21l12 8q-7 4-11 11zM95 21l-12 8q7 4 11 11z" fill="#eeabc9" />
      <path d="M53 24q7 14 14 0z" fill="#e9c86f" />
      {mood.eyes === "happy" ? (
        <path d="M32 55q7-9 14 0M74 55q7-9 14 0" {...line} />
      ) : (
        <>
          <circle cx="39" cy="53" r={mood.eyes === "wide" ? 7 : 4.5} fill="#242124" />
          <circle cx="81" cy="53" r={mood.eyes === "wide" ? 7 : 4.5} fill="#242124" />
          {mood.eyes === "wide" && (
            <>
              <circle cx="41" cy="50.5" r="2.2" fill="#fff" />
              <circle cx="83" cy="50.5" r="2.2" fill="#fff" />
            </>
          )}
        </>
      )}
      <path d="M55 62h10l-5 6z" fill="#b84357" />
      <path d={mood.mouth} {...line} fill={level === 5 ? "#b84357" : "none"} />
      <path d="M4 60l17 3M5 74l17-3M116 60l-17 3M115 74l-17-3" {...line} strokeWidth={2} />
    </svg>
  );
}
