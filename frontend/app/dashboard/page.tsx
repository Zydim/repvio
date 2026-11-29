"use client";

import { useEffect, useMemo, useState } from "react";
import { useSession } from "next-auth/react";
import Link from "next/link";
import HistoryTable from "@/components/HistoryTable";
import ProgressChart from "@/components/ProgressChart";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import { scoreTextColor } from "@/components/TickScore";
import { HistorySession, getHistory, api } from "@/lib/api";

function Figures({ sessions }: { sessions: HistorySession[] }) {
  const stats = useMemo(() => {
    const scores = sessions.map((s) => s.score);
    const recent = scores.slice(0, 5); // History kommt neueste zuerst
    return {
      count: sessions.length,
      best: Math.max(...scores),
      avg: Math.round(recent.reduce((a, b) => a + b, 0) / recent.length),
      exercises: new Set(sessions.map((s) => s.exercise_type)).size,
    };
  }, [sessions]);

  const items = [
    { k: String(stats.count), v: "Analysen", cls: "text-chalk" },
    { k: String(stats.best), v: "Bester Score", cls: scoreTextColor(stats.best) },
    { k: String(stats.avg), v: "Ø letzte 5", cls: scoreTextColor(stats.avg) },
    { k: String(stats.exercises), v: stats.exercises === 1 ? "Übung" : "Übungen", cls: "text-chalk" },
  ];

  return (
    <dl className="grid grid-cols-2 border border-line bg-surface sm:grid-cols-4">
      {items.map((f, i) => (
        <div
          key={f.v}
          className={`px-5 py-5 ${i % 2 === 1 ? "border-l border-line" : ""} ${i >= 2 ? "border-t border-line sm:border-t-0" : ""} ${
            i === 2 ? "sm:border-l" : ""
          }`}
        >
          <dt className="font-mono text-[11px] uppercase tracking-wider text-zinc-500">{f.v}</dt>
          <dd className={`mt-2 font-display text-5xl font-extrabold leading-none tabular ${f.cls}`}>{f.k}</dd>
        </div>
      ))}
    </dl>
  );
}

export default function DashboardPage() {
  const { data: session } = useSession();
  const [sessions, setSessions] = useState<HistorySession[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Beta Feedback
  const [feedbackText, setFeedbackText] = useState("");
  const [feedbackSending, setFeedbackSending] = useState(false);
  const [feedbackSuccess, setFeedbackSuccess] = useState(false);
  const [feedbackError, setFeedbackError] = useState<string | null>(null);

  useEffect(() => {
    if (!session?.user?.email) return;
    setLoading(true);
    getHistory(session.user.email)
      .then(setSessions)
      .catch((err) => {
        const msg = err?.response?.data?.detail ?? err?.message ?? "Unbekannter Fehler";
        setError(`Dein Verlauf konnte nicht geladen werden (${msg}). Lade die Seite neu.`);
      })
      .finally(() => setLoading(false));
  }, [session?.user?.email]);

  async function handleFeedbackSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!feedbackText.trim()) return;
    setFeedbackSending(true);
    setFeedbackError(null);
    try {
      await api.post("/auth/beta-feedback", { message: feedbackText.trim() });
      setFeedbackSuccess(true);
      setFeedbackText("");
    } catch {
      setFeedbackError("Senden fehlgeschlagen. Bitte versuche es noch einmal.");
    } finally {
      setFeedbackSending(false);
    }
  }

  return (
    <div className="min-h-screen bg-ink text-chalk flex flex-col">
      <Navbar />

      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-10 md:px-8 md:py-14">
        <div className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <h1 className="font-display text-5xl font-extrabold uppercase leading-[0.9] md:text-7xl">Verlauf</h1>
          <Link
            href="/analyze"
            className="inline-flex items-center justify-center self-start rounded-md bg-signal px-5 py-2.5 text-sm font-semibold text-ink hover:bg-signal-soft transition-colors sm:self-auto"
          >
            Neue Analyse
          </Link>
        </div>

        {loading && <p className="py-16 font-mono text-xs text-zinc-500">Verlauf wird geladen …</p>}
        {error && <p className="mb-6 border-l-2 border-low pl-4 text-sm text-low">{error}</p>}

        {sessions !== null && !loading && (
          <div className="space-y-6">
            {sessions.length > 0 && <Figures sessions={sessions} />}
            <ProgressChart sessions={sessions} />
            <HistoryTable sessions={sessions} />
          </div>
        )}

        {/* Beta Feedback */}
        <section className="mt-14 grid gap-6 border-t border-line pt-10 md:grid-cols-[1fr_1.6fr] md:gap-12">
          <div>
            <h2 className="font-display text-3xl font-extrabold uppercase leading-none">Beta-Feedback</h2>
            <p className="mt-3 max-w-xs text-sm text-zinc-400">
              Was gefällt dir, was fehlt? Dein Feedback ist anonym, sei ruhig ehrlich.
            </p>
          </div>
          {feedbackSuccess ? (
            <p className="self-center border-l-2 border-good pl-4 text-sm text-good">
              Danke, dein Feedback ist angekommen.
            </p>
          ) : (
            <form onSubmit={handleFeedbackSubmit} className="space-y-3">
              <label htmlFor="beta-feedback" className="sr-only">
                Dein Feedback
              </label>
              <textarea
                id="beta-feedback"
                value={feedbackText}
                onChange={(e) => setFeedbackText(e.target.value)}
                placeholder="z. B. Die Analyse bei Klimmzügen war genau. Ich würde mir noch wünschen …"
                rows={4}
                maxLength={2000}
                className="w-full resize-none border border-line bg-surface px-4 py-3 text-sm text-zinc-200 placeholder-zinc-600 transition-colors focus:border-zinc-500 focus:outline-none"
              />
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs text-zinc-600 tabular">{feedbackText.length}/2000</span>
                <button
                  type="submit"
                  disabled={!feedbackText.trim() || feedbackSending}
                  className="rounded-md bg-chalk px-5 py-2 text-sm font-semibold text-ink transition-colors hover:bg-white disabled:cursor-not-allowed disabled:opacity-40"
                >
                  {feedbackSending ? "Wird gesendet …" : "Feedback senden"}
                </button>
              </div>
              {feedbackError && <p className="text-xs text-low">{feedbackError}</p>}
            </form>
          )}
        </section>
      </main>

      <Footer />
    </div>
  );
}
