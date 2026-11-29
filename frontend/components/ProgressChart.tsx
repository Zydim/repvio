"use client";

import { useState, useMemo } from "react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ReferenceLine,
} from "recharts";
import { HistorySession } from "@/lib/api";

interface Props {
  sessions: HistorySession[];
}

// Werte aus globals.css (@theme) – Recharts braucht echte Farbwerte
const C = {
  chalk: "#ece8df",
  signal: "#ff5b1f",
  line: "#2c2a25",
  muted: "#9a9488",
  surface: "#1a1916",
};

type Point = { index: number; date: string; score: number; exercise: string };

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function ChartTooltip({ active, payload }: any) {
  if (!active || !payload?.length) return null;
  const d: Point = payload[0].payload;
  return (
    <div className="border border-line bg-ink px-3 py-2 font-mono text-xs">
      <p className="text-zinc-500">
        {d.date} · Nr. {d.index}
      </p>
      <p className="mt-0.5 text-chalk">
        <span className="text-sm font-semibold">{d.score}</span>/100
      </p>
    </div>
  );
}

export default function ProgressChart({ sessions }: Props) {
  const exercises = useMemo(() => {
    // nach Häufigkeit sortiert – meist trainierte Übung zuerst
    const counts = new Map<string, number>();
    sessions.forEach((s) => counts.set(s.exercise_type, (counts.get(s.exercise_type) ?? 0) + 1));
    return [...counts.entries()].sort((a, b) => b[1] - a[1]).map(([ex]) => ex);
  }, [sessions]);

  const [selected, setSelected] = useState<string>(exercises[0] || "");

  const data: Point[] = useMemo(
    () =>
      [...sessions]
        .filter((s) => s.exercise_type === selected)
        .reverse()
        .map((s, i) => ({
          index: i + 1,
          date: new Date(s.created_at).toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit" }),
          score: s.score,
          exercise: s.exercise_type,
        })),
    [sessions, selected]
  );

  const avg = useMemo(() => {
    if (!data.length) return 0;
    const recent = data.slice(-5);
    return Math.round(recent.reduce((sum, s) => sum + s.score, 0) / recent.length);
  }, [data]);

  const delta = data.length >= 2 ? data[data.length - 1].score - data[0].score : null;

  if (sessions.length < 2) return null;

  const lastIndex = data.length;

  return (
    <section className="border border-line bg-surface">
      <header className="flex flex-col gap-4 border-b border-line px-5 py-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h2 className="font-display text-2xl font-extrabold uppercase leading-none text-chalk">Fortschritt</h2>
          {delta !== null && (
            <p className="mt-2 font-mono text-xs text-zinc-400">
              Seit der ersten {selected}-Analyse:{" "}
              <span className={delta > 0 ? "text-good" : delta < 0 ? "text-low" : "text-chalk"}>
                {delta > 0 ? `+${delta}` : delta} Punkte
              </span>
            </p>
          )}
        </div>

        {exercises.length > 1 && (
          <div className="-mx-1 flex flex-wrap gap-x-1 gap-y-1" role="tablist" aria-label="Übung wählen">
            {exercises.map((ex) => (
              <button
                key={ex}
                role="tab"
                aria-selected={selected === ex}
                onClick={() => setSelected(ex)}
                className={`border-b-2 px-1 pb-1 text-sm transition-colors ${
                  selected === ex
                    ? "border-signal text-chalk"
                    : "border-transparent text-zinc-500 hover:text-zinc-200"
                }`}
              >
                {ex}
              </button>
            ))}
          </div>
        )}
      </header>

      {data.length < 2 ? (
        <p className="px-5 py-10 text-sm text-zinc-400">
          Für {selected} gibt es erst eine Analyse. Ab der zweiten siehst du hier deinen Verlauf.
        </p>
      ) : (
        <div className="h-52 px-2 pt-5 pb-2 md:h-64">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ top: 8, right: 36, bottom: 0, left: 0 }}>
              <CartesianGrid vertical={false} stroke={C.line} />
              <XAxis
                dataKey="index"
                tickFormatter={(v) => data[v - 1]?.date ?? ""}
                tick={{ fill: C.muted, fontSize: 11, fontFamily: "var(--font-mono)" }}
                axisLine={{ stroke: C.line }}
                tickLine={false}
              />
              <YAxis
                domain={[0, 100]}
                ticks={[0, 25, 50, 75, 100]}
                tick={{ fill: C.muted, fontSize: 11, fontFamily: "var(--font-mono)" }}
                axisLine={false}
                tickLine={false}
                width={32}
              />
              <Tooltip content={<ChartTooltip />} cursor={{ stroke: C.line }} />
              <ReferenceLine
                y={avg}
                stroke={C.muted}
                strokeDasharray="3 4"
                label={{ value: `Ø ${avg}`, fill: C.muted, fontSize: 11, position: "right", fontFamily: "var(--font-mono)" }}
              />
              <Line
                type="linear"
                dataKey="score"
                stroke={C.chalk}
                strokeWidth={2}
                isAnimationActive={false}
                // eslint-disable-next-line @typescript-eslint/no-explicit-any
                dot={(props: any) => {
                  const last = props.payload.index === lastIndex;
                  return (
                    <rect
                      key={props.payload.index}
                      x={props.cx - (last ? 5 : 3)}
                      y={props.cy - (last ? 5 : 3)}
                      width={last ? 10 : 6}
                      height={last ? 10 : 6}
                      fill={last ? C.signal : C.chalk}
                      stroke={C.surface}
                      strokeWidth={2}
                    />
                  );
                }}
                activeDot={{ r: 5, fill: C.signal, stroke: C.surface, strokeWidth: 2 }}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  );
}
