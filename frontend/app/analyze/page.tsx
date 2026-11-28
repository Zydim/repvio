"use client";

import { useState } from "react";
import { useSession } from "next-auth/react";
import VideoUploader from "@/components/VideoUploader";
import FeedbackCard from "@/components/FeedbackCard";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import OnboardingModal from "@/components/OnboardingModal";
import { AnalysisResponse, api } from "@/lib/api";

const EXERCISE_GROUPS: { name: string; items: { id: string; label: string }[] }[] = [
  {
    name: "Drücken",
    items: [
      { id: "Bankdrücken", label: "Bankdrücken" },
      { id: "Schrägbankdrücken", label: "Schrägbank" },
      { id: "Dips", label: "Dips" },
      { id: "Schulterpress Kurzhantel", label: "Schulterpress KH" },
    ],
  },
  {
    name: "Ziehen",
    items: [
      { id: "Klimmzüge", label: "Klimmzüge" },
      { id: "Chin-Ups", label: "Chin-Ups" },
      { id: "Muscle-Ups", label: "Muscle-Ups" },
      { id: "Rudern Kabelzug", label: "Rudern Kabel" },
      { id: "Face Pulls Kabelturm", label: "Face Pulls" },
    ],
  },
  {
    name: "Beine & Hüfte",
    items: [
      { id: "Kniebeuge", label: "Kniebeuge" },
      { id: "Front Squat", label: "Front Squat" },
      { id: "Zercher Squat", label: "Zercher Squat" },
      { id: "Kreuzheben", label: "Kreuzheben" },
      { id: "Rumänisches Kreuzheben", label: "RDL" },
      { id: "Hip Thrust", label: "Hip Thrust" },
      { id: "Bulgarian Split Squat", label: "Bulgarian SS" },
      { id: "Step Up Kabelzug", label: "Step Up Kabel" },
      { id: "Ausfallschritte", label: "Ausfallschritte" },
    ],
  },
  {
    name: "Isolation",
    items: [
      { id: "Seitheben Kabelturm", label: "Seitheben Kabel" },
      { id: "Hammer Curls", label: "Hammer Curls" },
    ],
  },
];

const DEFAULT_CAMERA_TIP = "Von der Seite · Handy auf Hüfthöhe anlehnen (auf einer Bank, Tasche oder Hantelablage)";

// Nur Ausnahmen vom Standard
const CAMERA_TIPS: Record<string, string> = {
  "Front Squat":          "Schräg von vorne (45°) · Hüfthöhe — nur so sind die Ellbogen sichtbar",
  "Seitheben Kabelturm":  "Schräg von vorne (45°) · Schulterhöhe — zeigt ob die Arme wirklich seitlich gehen",
  "Face Pulls Kabelturm": "Schräg von hinten · Schulterhöhe — zeigt Ellbogenhöhe und Rotation",
  "Hip Thrust":           "Von der Seite · Handy auf den Boden legen (ca. 20–30 cm) — Hüftstreckung oben sichtbar",
};

const MUSCLE_FOCUS: Record<string, string[]> = {
  "Schrägbankdrücken":        ["Obere Brust", "Brust allgemein"],
  "Dips":                     ["Brust", "Trizeps"],
  "Klimmzüge":                ["Latissimus / Rücken"],
  "Muscle-Ups":               ["Gesamtkette"],
  "Chin-Ups":                 ["Latissimus / Rücken", "Bizeps"],
  "Seitheben Kabelturm":      ["Mittlerer Deltamuskel"],
  "Schulterpress Kurzhantel": ["Vordere / Mittlere Schulter"],
  "Kniebeuge":                ["Quadrizeps", "Gesäß / Glutes", "Gesamt (Beine + Core)"],
  "Front Squat":              ["Quadrizeps", "Gesamt (Beine + Core)"],
  "Zercher Squat":            ["Quadrizeps", "Gesäß / Glutes", "Gesamt (Beine + Core)"],
  "Kreuzheben":               ["Gesäß / Hamstrings", "Gesamt"],
  "Hip Thrust":               ["Gesäß / Glutes", "Hamstrings"],
  "Face Pulls Kabelturm":     ["Hintere Schulter"],
  "Step Up Kabelzug":         ["Quadrizeps", "Gesäß / Glutes", "Gesamt (Beine + Core)"],
  "Bulgarian Split Squat":    ["Quadrizeps", "Gesäß / Glutes", "Hamstrings"],
  "Rudern Kabelzug":          ["Latissimus / Rücken", "Hintere Schulter / Rhomboids"],
  "Rumänisches Kreuzheben":   ["Gesäß / Glutes", "Hamstrings"],
  "Ausfallschritte":          ["Quadrizeps", "Gesäß / Glutes"],
};

export default function AnalyzePage() {
  const { data: session } = useSession();
  const [exercise, setExercise] = useState<string | null>(null);
  const [muscleFocus, setMuscleFocus] = useState<string | null>(null);
  const [result, setResult] = useState<AnalysisResponse | null>(null);

  const userEmail = session?.user?.email ?? "";
  const [analysisFeedbackSent, setAnalysisFeedbackSent] = useState(false);

  function handleResult(res: AnalysisResponse) {
    setResult(res);
    setAnalysisFeedbackSent(false);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function submitAnalysisFeedback(helpful: boolean, scoreRating?: string) {
    if (!result) return;
    setAnalysisFeedbackSent(true);
    try {
      await api.post("/analyze/feedback", {
        session_id: result.session_id,
        exercise_type: result.exercise_type,
        score: result.score,
        helpful,
        score_rating: scoreRating ?? null,
      });
    } catch {
      // silent fail — feedback verloren ist ok
    }
  }

  function selectExercise(id: string) {
    setExercise(id);
    const opts = MUSCLE_FOCUS[id];
    setMuscleFocus(opts?.length === 1 ? opts[0] : null);
  }

  const focusOptions = exercise ? MUSCLE_FOCUS[exercise] : undefined;
  const hasFocusStep = !!focusOptions && focusOptions.length > 1;

  return (
    <div className="min-h-screen bg-ink flex flex-col">
      <OnboardingModal />
      <Navbar />

      <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-10 md:px-8 md:py-14">
        <p className="font-mono text-xs uppercase tracking-[0.18em] text-zinc-500 mb-3">Neue Analyse</p>
        <h1 className="font-display text-5xl md:text-7xl font-extrabold uppercase leading-[0.88] mb-10 md:mb-14">
          Technik
          <br />
          analysieren
        </h1>

        {/* Ergebnis */}
        {result && (
          <div className="mb-10">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="font-mono text-xs uppercase tracking-[0.14em] text-zinc-400">Dein Feedback</h2>
              <button
                onClick={() => setResult(null)}
                className="text-sm text-chalk underline underline-offset-4 decoration-zinc-600 hover:decoration-chalk"
              >
                Neue Analyse
              </button>
            </div>

            <div className="mb-4 flex flex-col gap-3 border border-line px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
              {analysisFeedbackSent ? (
                <p className="text-sm text-good">Danke — dein Feedback hilft, die Bewertung genauer zu machen.</p>
              ) : (
                <>
                  <p className="text-sm text-zinc-300">War der Score fair?</p>
                  <div className="flex gap-2">
                    {(
                      [
                        ["zu_streng", "Zu streng"],
                        ["passt", "Passt"],
                        ["zu_grosszuegig", "Zu großzügig"],
                      ] as const
                    ).map(([rating, label]) => (
                      <button
                        key={rating}
                        onClick={() => submitAnalysisFeedback(rating === "passt", rating)}
                        className="rounded-md border border-line px-3 py-1.5 text-sm text-zinc-300 hover:border-chalk hover:text-chalk transition-colors"
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                </>
              )}
            </div>

            <FeedbackCard {...result.feedback} selectedExercise={result.exercise_type} />
          </div>
        )}

        {!result && (
          <div className="space-y-12">
            {/* 01 Übung */}
            <section>
              <StepLabel n="01">Übung wählen</StepLabel>
              <div className="space-y-6">
                {EXERCISE_GROUPS.map((g) => (
                  <div key={g.name}>
                    <p className="mb-2 text-xs text-zinc-500">{g.name}</p>
                    <div className="flex flex-wrap gap-2">
                      {g.items.map((ex) => {
                        const active = exercise === ex.id;
                        return (
                          <button
                            key={ex.id}
                            onClick={() => selectExercise(ex.id)}
                            aria-pressed={active}
                            className={`rounded-md border px-3.5 py-2 text-sm transition-colors ${
                              active
                                ? "border-signal bg-signal text-ink font-semibold"
                                : "border-line text-zinc-300 hover:border-zinc-500 hover:text-chalk"
                            }`}
                          >
                            {ex.label}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                ))}
              </div>
            </section>

            {/* 02 Fokus */}
            {hasFocusStep && (
              <section>
                <StepLabel n="02">Welchen Muskel willst du treffen?</StepLabel>
                <div className="flex flex-wrap gap-2">
                  {focusOptions!.map((muscle) => {
                    const active = muscleFocus === muscle;
                    return (
                      <button
                        key={muscle}
                        onClick={() => setMuscleFocus(muscle)}
                        aria-pressed={active}
                        className={`rounded-md border px-3.5 py-2 text-sm transition-colors ${
                          active
                            ? "border-chalk bg-chalk text-ink font-semibold"
                            : "border-line text-zinc-300 hover:border-zinc-500 hover:text-chalk"
                        }`}
                      >
                        {muscle}
                      </button>
                    );
                  })}
                </div>
              </section>
            )}

            {/* 03 Video */}
            <section>
              <StepLabel n={hasFocusStep ? "03" : "02"}>Video hochladen</StepLabel>
              {exercise ? (
                <>
                  <div className="mb-5 border-l-2 border-signal pl-4">
                    <p className="text-sm text-chalk">{CAMERA_TIPS[exercise] ?? DEFAULT_CAMERA_TIP}</p>
                    <ul className="mt-3 grid grid-cols-1 gap-x-6 gap-y-1.5 text-sm text-zinc-400 sm:grid-cols-2">
                      <li>Ganzer Körper im Bild</li>
                      <li>Gutes Licht, kein Gegenlicht</li>
                      <li>2–3 Wiederholungen</li>
                      <li>Maximal 15 Sekunden</li>
                    </ul>
                  </div>
                  <VideoUploader
                    exerciseType={exercise}
                    muscleFocus={muscleFocus}
                    userEmail={userEmail}
                    onResult={handleResult}
                  />
                </>
              ) : (
                <p className="border border-dashed border-line px-5 py-8 text-sm text-zinc-500">
                  Wähle oben zuerst eine Übung.
                </p>
              )}
            </section>
          </div>
        )}
      </main>

      <Footer />
    </div>
  );
}

function StepLabel({ n, children }: { n: string; children: React.ReactNode }) {
  return (
    <h2 className="mb-5 flex items-baseline gap-3 border-b border-line pb-3">
      <span className="font-mono text-sm text-signal">{n}</span>
      <span className="text-lg font-semibold text-chalk">{children}</span>
    </h2>
  );
}
