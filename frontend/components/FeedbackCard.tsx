"use client";

import { useState } from "react";
import { ChevronDown, Share2, Check, Info } from "lucide-react";
import { FeedbackResult, NaechsterSchritt, Teilscores } from "@/lib/api";
import TickScore, { scoreTextColor } from "@/components/TickScore";

const TEILSCORE_LABELS: Record<keyof Teilscores, string> = {
  haltung: "Haltung & Wirbelsäule",
  gelenke: "Gelenkstellungen",
  rom: "Bewegungsumfang",
  bewegungsfluss: "Bewegungsfluss",
  gesamteindruck: "Gesamteindruck",
};

const SCORE_LABELS = [
  { min: 90, range: "90–99", label: "Elite-Technik" },
  { min: 80, range: "80–89", label: "Sehr gute Technik" },
  { min: 65, range: "65–79", label: "Solide Grundtechnik" },
  { min: 50, range: "50–64", label: "Mehrere Verbesserungspunkte" },
  { min: 0, range: "< 50", label: "Grundlegende Probleme" },
];

function riskTone(risiko: string) {
  const l = risiko.toLowerCase();
  if (l.startsWith("erhöht") || l.startsWith("hoch")) return { dot: "bg-low", text: "text-low" };
  if (l.startsWith("mittel")) return { dot: "bg-mid", text: "text-mid" };
  return { dot: "bg-good", text: "text-good" };
}

function SectionLabel({ n, children, accent = false }: { n?: string; children: React.ReactNode; accent?: boolean }) {
  return (
    <p className={`mb-3 flex items-baseline gap-3 font-mono text-[11px] uppercase tracking-[0.14em] ${accent ? "text-signal" : "text-zinc-400"}`}>
      {n && <span className="text-zinc-500">{n}</span>}
      {children}
    </p>
  );
}

export default function FeedbackCard({
  exercise_detected,
  score,
  teilscores,
  overall,
  positives,
  corrections,
  verletzungsrisiko,
  cue,
  naechste_schritte,
  selectedExercise,
}: FeedbackResult & { selectedExercise?: string }) {
  const [correctionsOpen, setCorrectionsOpen] = useState(false);
  const [scoreInfoOpen, setScoreInfoOpen] = useState(false);
  const [copied, setCopied] = useState(false);

  const quickFix = corrections?.[0] ?? null;
  const remainingCorrections = corrections?.slice(1) ?? [];
  const scoreLabel = SCORE_LABELS.find((l) => score >= l.min);
  const wrongExercise = exercise_detected && selectedExercise && exercise_detected !== selectedExercise;

  async function handleShare() {
    const text = `Mein Repvio-Score: ${score}/100 — ${scoreLabel?.label ?? ""}\n\n${overall}`;
    if (typeof navigator !== "undefined" && navigator.share) {
      try {
        await navigator.share({ title: "Repvio Technik-Analyse", text });
      } catch {
        /* abgebrochen */
      }
    } else {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  }

  let section = 0;
  const nextN = () => String(++section).padStart(2, "0");

  return (
    <article className="border border-line bg-surface">
      {/* Kopfzeile */}
      <header className="flex items-center justify-between border-b border-line px-5 py-3">
        <p className="font-mono text-[11px] uppercase tracking-wider text-zinc-500 truncate">
          Protokoll · {selectedExercise ?? exercise_detected ?? "Analyse"}
        </p>
        <div className="flex items-center gap-1 shrink-0">
          <button
            onClick={() => setScoreInfoOpen(!scoreInfoOpen)}
            className="p-1.5 text-zinc-500 hover:text-chalk transition-colors"
            aria-label="Score-Skala anzeigen"
            aria-expanded={scoreInfoOpen}
          >
            <Info className="w-4 h-4" />
          </button>
          <button
            onClick={handleShare}
            className="p-1.5 text-zinc-500 hover:text-chalk transition-colors"
            aria-label="Analyse teilen"
          >
            {copied ? <Check className="w-4 h-4 text-good" /> : <Share2 className="w-4 h-4" />}
          </button>
        </div>
      </header>

      {wrongExercise && (
        <div className="border-b border-line border-l-2 border-l-mid px-5 py-3 text-sm">
          <p className="font-semibold text-mid">Andere Übung erkannt</p>
          <p className="mt-0.5 text-zinc-300">
            Du hast <strong>{selectedExercise}</strong> gewählt, das Video zeigt aber <strong>{exercise_detected}</strong>.
            Der Score ist deshalb begrenzt.
          </p>
        </div>
      )}

      {/* Score + Gesamturteil */}
      <div className="grid gap-6 border-b border-line px-5 py-6 sm:grid-cols-[auto_1fr] sm:gap-8">
        <div>
          <p className="font-mono text-[11px] uppercase tracking-wider text-zinc-500 mb-1">Gesamtscore</p>
          <p className={`font-display text-[96px] leading-[0.8] font-extrabold tabular ${scoreTextColor(score)}`}>
            {score}
            <span className="ml-1 align-top font-mono text-base font-normal text-zinc-500">/100</span>
          </p>
          {scoreLabel && <p className="mt-3 font-mono text-xs text-zinc-300">{scoreLabel.label}</p>}
        </div>
        <p className="self-end text-[15px] leading-relaxed text-zinc-200">{overall}</p>
      </div>

      {scoreInfoOpen && (
        <dl className="grid grid-cols-[4.5rem_1fr] gap-y-1.5 border-b border-line bg-ink px-5 py-4 font-mono text-xs">
          {SCORE_LABELS.map((l) => (
            <div key={l.min} className="contents">
              <dt className={l === scoreLabel ? "text-signal" : "text-zinc-500"}>{l.range}</dt>
              <dd className={l === scoreLabel ? "text-chalk" : "text-zinc-400"}>{l.label}</dd>
            </div>
          ))}
        </dl>
      )}

      {/* Teilscores */}
      {teilscores && (
        <section className="border-b border-line px-5 py-5">
          <SectionLabel n={nextN()}>Bewertung im Detail</SectionLabel>
          <div className="space-y-3.5">
            {(Object.keys(TEILSCORE_LABELS) as (keyof Teilscores)[]).map((key) => (
              <TickScore key={key} label={TEILSCORE_LABELS[key]} value={teilscores[key]} />
            ))}
          </div>
        </section>
      )}

      {/* Wichtigste Korrektur */}
      {quickFix && (
        <section className="border-b border-line border-l-2 border-l-signal px-5 py-5">
          <SectionLabel n={nextN()} accent>
            Wichtigste Korrektur
          </SectionLabel>
          <p className="font-semibold text-chalk">{quickFix.fehler}</p>
          <p className="mt-1.5 text-sm leading-relaxed text-zinc-300">{quickFix.korrektur}</p>
        </section>
      )}

      {/* Cue */}
      {cue && (
        <section className="border-b border-line px-5 py-5">
          <SectionLabel n={nextN()}>Dein Cue fürs nächste Set</SectionLabel>
          <p className="font-display text-3xl md:text-4xl font-bold uppercase leading-[0.95] text-chalk">„{cue}“</p>
        </section>
      )}

      {/* Belastung */}
      {verletzungsrisiko && (
        <section className="border-b border-line px-5 py-5">
          <SectionLabel n={nextN()}>Biomechanische Belastung</SectionLabel>
          <p className="flex items-start gap-3 text-sm text-zinc-300">
            <span className={`mt-1.5 h-2 w-2 shrink-0 ${riskTone(verletzungsrisiko).dot}`} aria-hidden />
            <span>{verletzungsrisiko}</span>
          </p>
        </section>
      )}

      {/* Stärken */}
      {positives?.length > 0 && (
        <section className="border-b border-line px-5 py-5">
          <SectionLabel n={nextN()}>Was gut war</SectionLabel>
          <ul className="space-y-2.5">
            {positives.map((p, i) => (
              <li key={i} className="flex items-start gap-3 text-sm text-zinc-200">
                <span className="mt-[3px] font-mono text-xs text-good" aria-hidden>
                  +
                </span>
                {p}
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* Alle Korrekturen */}
      {remainingCorrections.length > 0 && (
        <section className="border-b border-line">
          <button
            onClick={() => setCorrectionsOpen(!correctionsOpen)}
            className="flex w-full items-center justify-between px-5 py-4 font-mono text-[11px] uppercase tracking-[0.14em] text-zinc-400 hover:text-chalk transition-colors"
            aria-expanded={correctionsOpen}
          >
            <span>Alle Korrekturen ({corrections.length})</span>
            <ChevronDown className={`w-4 h-4 transition-transform ${correctionsOpen ? "rotate-180" : ""}`} />
          </button>
          {correctionsOpen && (
            <ol className="divide-y divide-line border-t border-line">
              {corrections.map((c, i) => (
                <li key={i} className="grid grid-cols-[2rem_1fr] px-5 py-4 text-sm">
                  <span className="font-mono text-xs text-zinc-600 pt-0.5">{String(i + 1).padStart(2, "0")}</span>
                  <div>
                    <p className="font-medium text-chalk">{c.fehler}</p>
                    <p className="mt-1 text-zinc-400">{c.korrektur}</p>
                  </div>
                </li>
              ))}
            </ol>
          )}
        </section>
      )}

      {/* Nächste Schritte */}
      {naechste_schritte?.length > 0 && (
        <section className="px-5 py-5">
          <SectionLabel n={nextN()}>So holst du mehr Punkte</SectionLabel>
          <ul className="divide-y divide-line border-y border-line">
            {naechste_schritte.map((s, i) => {
              const item = typeof s === "object" && s !== null && "tipp" in s ? (s as NaechsterSchritt) : null;
              return (
                <li key={i} className="flex items-start justify-between gap-4 py-3.5">
                  <p className="text-sm leading-relaxed text-zinc-200">{item ? item.tipp : (s as string)}</p>
                  {item?.score_potenzial && (
                    <span className="shrink-0 font-mono text-xs text-good whitespace-nowrap pt-0.5">{item.score_potenzial}</span>
                  )}
                </li>
              );
            })}
          </ul>
        </section>
      )}
    </article>
  );
}
