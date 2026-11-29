"use client";

import { useState } from "react";
import Link from "next/link";
import { ChevronDown } from "lucide-react";
import { HistorySession, SessionDetail, getSession, api } from "@/lib/api";
import FeedbackCard from "@/components/FeedbackCard";
import { scoreTextColor } from "@/components/TickScore";

interface HistoryTableProps {
  sessions: HistorySession[];
}

const RATINGS = [
  { key: "zu_streng", label: "Zu streng" },
  { key: "passt", label: "Passt" },
  { key: "zu_grosszuegig", label: "Zu großzügig" },
] as const;

function formatDay(iso: string) {
  return new Date(iso).toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit", year: "2-digit" });
}
function formatTime(iso: string) {
  return new Date(iso).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
}

export default function HistoryTable({ sessions }: HistoryTableProps) {
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [details, setDetails] = useState<Record<number, SessionDetail>>({});
  const [loadingId, setLoadingId] = useState<number | null>(null);
  const [failedId, setFailedId] = useState<number | null>(null);
  const [ratedIds, setRatedIds] = useState<Set<number>>(new Set());

  async function submitRating(sessionId: number, exerciseType: string, score: number, rating: string) {
    setRatedIds((prev) => new Set(prev).add(sessionId));
    try {
      await api.post("/analyze/feedback", {
        session_id: sessionId,
        exercise_type: exerciseType,
        score,
        helpful: rating === "passt",
        score_rating: rating,
      });
    } catch {
      /* silent fail */
    }
  }

  async function toggleRow(sessionId: number) {
    if (expandedId === sessionId) {
      setExpandedId(null);
      return;
    }
    setExpandedId(sessionId);
    setFailedId(null);
    if (!details[sessionId]) {
      setLoadingId(sessionId);
      try {
        const detail = await getSession(sessionId);
        setDetails((prev) => ({ ...prev, [sessionId]: detail }));
      } catch {
        setFailedId(sessionId);
      } finally {
        setLoadingId(null);
      }
    }
  }

  if (sessions.length === 0) {
    return (
      <div className="border border-line bg-surface px-5 py-12 md:px-8">
        <p className="font-display text-3xl font-extrabold uppercase leading-none text-chalk">Noch leer</p>
        <p className="mt-3 max-w-sm text-sm text-zinc-400">
          Lade dein erstes Trainings-Video hoch. Jede Analyse landet hier, damit du sehen kannst, wie sich deine Technik entwickelt.
        </p>
        <Link
          href="/analyze"
          className="mt-6 inline-flex items-center rounded-md bg-signal px-5 py-2.5 text-sm font-semibold text-ink hover:bg-signal-soft transition-colors"
        >
          Erstes Video analysieren
        </Link>
      </div>
    );
  }

  return (
    <section className="border border-line bg-surface">
      <header className="flex items-end justify-between border-b border-line px-5 py-4">
        <h2 className="font-display text-2xl font-extrabold uppercase leading-none text-chalk">Alle Analysen</h2>
        <p className="font-mono text-xs text-zinc-500 tabular">{sessions.length} gesamt</p>
      </header>

      <ul className="divide-y divide-line">
        {sessions.map((s) => {
          const open = expandedId === s.session_id;
          return (
            <li key={s.session_id}>
              <button
                onClick={() => toggleRow(s.session_id)}
                aria-expanded={open}
                className={`grid w-full grid-cols-[3.5rem_minmax(0,1fr)_auto] items-center gap-4 px-5 py-4 text-left transition-colors hover:bg-ink/60 sm:grid-cols-[4rem_10rem_minmax(0,1fr)_auto] ${
                  open ? "bg-ink/60" : ""
                }`}
              >
                <span className={`font-display text-4xl font-extrabold leading-none tabular ${scoreTextColor(s.score)}`}>
                  {s.score}
                </span>
                <span className="min-w-0">
                  <span className="block truncate font-medium text-chalk">{s.exercise_type}</span>
                  <span className="mt-0.5 block font-mono text-xs text-zinc-500 tabular">
                    {formatDay(s.created_at)}, {formatTime(s.created_at)}
                  </span>
                </span>
                <span className="hidden truncate text-sm text-zinc-400 sm:block">{s.overall}</span>
                <ChevronDown
                  className={`h-4 w-4 shrink-0 text-zinc-500 transition-transform ${open ? "rotate-180" : ""}`}
                  aria-hidden
                />
              </button>

              {open && (
                <div className="border-t border-line bg-ink px-3 py-4 sm:px-5 sm:py-5">
                  {loadingId === s.session_id ? (
                    <p className="py-6 font-mono text-xs text-zinc-500">Protokoll wird geladen …</p>
                  ) : failedId === s.session_id ? (
                    <p className="py-6 text-sm text-low">
                      Die Analyse konnte nicht geladen werden. Klappe die Zeile zu und öffne sie erneut.
                    </p>
                  ) : details[s.session_id] ? (
                    <div className="space-y-4">
                      <FeedbackCard {...details[s.session_id].feedback} selectedExercise={s.exercise_type} />

                      <div className="flex flex-col gap-3 border border-line px-5 py-3.5 sm:flex-row sm:items-center sm:justify-between">
                        {ratedIds.has(s.session_id) ? (
                          <p className="text-sm text-good">Danke, deine Einschätzung hilft uns, die Bewertung zu verbessern.</p>
                        ) : (
                          <>
                            <p className="text-sm text-zinc-300">War der Score fair?</p>
                            <div className="flex">
                              {RATINGS.map((r, i) => (
                                <button
                                  key={r.key}
                                  onClick={() => submitRating(s.session_id, s.exercise_type, s.score, r.key)}
                                  className={`border border-line px-3 py-1.5 text-xs text-zinc-300 transition-colors hover:border-signal hover:text-chalk ${
                                    i > 0 ? "-ml-px" : ""
                                  }`}
                                >
                                  {r.label}
                                </button>
                              ))}
                            </div>
                          </>
                        )}
                      </div>
                    </div>
                  ) : null}
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
