/** Teilscore als 20 Striche — wie auf einem Bewertungsbogen. */
export function tierColor(value: number, max = 20) {
  const r = value / max;
  if (r >= 0.8) return "bg-good";
  if (r >= 0.6) return "bg-mid";
  return "bg-low";
}

export function scoreTextColor(score: number) {
  if (score >= 80) return "text-good";
  if (score >= 60) return "text-mid";
  return "text-low";
}

export default function TickScore({
  label,
  value,
  max = 20,
  compact = false,
}: {
  label: string;
  value: number;
  max?: number;
  compact?: boolean;
}) {
  const fill = tierColor(value, max);
  return (
    <div className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-1.5 sm:grid-cols-[11rem_minmax(0,1fr)_3rem]">
      <span className={`text-zinc-300 ${compact ? "text-xs" : "text-sm"} sm:col-auto`}>{label}</span>
      <span className="font-mono tabular text-xs text-zinc-400 text-right sm:order-last">
        <span className="text-chalk">{value}</span>/{max}
      </span>
      <div
        className="col-span-2 flex gap-[3px] sm:col-span-1"
        role="meter"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={max}
        aria-valuenow={value}
      >
        {Array.from({ length: max }).map((_, i) => (
          <span key={i} className={`h-3 flex-1 ${i < value ? fill : "bg-zinc-800"}`} />
        ))}
      </div>
    </div>
  );
}
