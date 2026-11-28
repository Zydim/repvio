"use client";

import Link from "next/link";
import { useSession } from "next-auth/react";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import TickScore from "@/components/TickScore";

const STEPS = [
  {
    n: "01",
    title: "Video hochladen",
    text: "Filme dein Set von der Seite — Kniebeuge, Bankdrücken, Kreuzheben und 17 weitere Übungen.",
  },
  {
    n: "02",
    title: "Technik wird bewertet",
    text: "Die Bewegung wird an den Umkehrpunkten geprüft — Haltung, Gelenke, Bewegungsumfang, Fluss.",
  },
  {
    n: "03",
    title: "Fortschritt verfolgen",
    text: "Jede Session wird gespeichert. Du siehst, wie deine Technik über Wochen besser wird.",
  },
];

const REASONS = [
  {
    title: "Präzises Feedback",
    text: "Erkennt Fehler, die du selbst nicht siehst — Kniestellung, Rückenposition, Tiefe.",
  },
  {
    title: "Verletzungsprävention",
    text: "Jede Analyse enthält eine Einschätzung der biomechanischen Belastung.",
  },
  {
    title: "Sofort-Ergebnisse",
    text: "Kein Warten auf einen Trainer. Feedback in unter 30 Sekunden, rund um die Uhr.",
  },
];

const SAMPLE = [
  { label: "Haltung & Wirbelsäule", value: 17 },
  { label: "Gelenkstellungen", value: 16 },
  { label: "Bewegungsumfang", value: 18 },
  { label: "Bewegungsfluss", value: 15 },
  { label: "Gesamteindruck", value: 17 },
];

function ScoreSheet() {
  const total = SAMPLE.reduce((s, x) => s + x.value, 0);
  return (
    <figure className="relative border border-line bg-surface">
      <div className="flex items-center justify-between border-b border-line px-5 py-3 font-mono text-[11px] uppercase tracking-wider text-zinc-500">
        <span>Protokoll · Kniebeuge</span>
        <span className="text-signal">Beispiel</span>
      </div>

      <div className="flex items-end justify-between gap-4 px-5 pt-6 pb-5 border-b border-line">
        <div>
          <p className="font-mono text-[11px] uppercase tracking-wider text-zinc-500 mb-1">Gesamtscore</p>
          <p className="font-display text-[88px] leading-[0.8] font-extrabold text-chalk tabular">
            {total}
            <span className="font-mono text-base font-normal text-zinc-500 align-top ml-1">/100</span>
          </p>
        </div>
        <p className="font-mono text-xs text-good text-right">
          Sehr gute
          <br />
          Technik
        </p>
      </div>

      <div className="space-y-3.5 px-5 py-5 border-b border-line">
        {SAMPLE.map((s) => (
          <TickScore key={s.label} label={s.label} value={s.value} compact />
        ))}
      </div>

      <div className="px-5 py-4 text-sm">
        <p className="font-mono text-[11px] uppercase tracking-wider text-signal mb-1">Korrektur</p>
        <p className="text-zinc-300">Knie in der Tiefe aktiv nach außen drücken — sie wandern leicht nach innen.</p>
      </div>
    </figure>
  );
}

export default function Home() {
  const { data: session } = useSession();
  const isLoggedIn = !!session?.user;
  const startHref = isLoggedIn ? "/analyze" : "/login";
  const startLabel = isLoggedIn ? "Jetzt analysieren" : "Kostenlos starten";

  return (
    <div className="min-h-screen bg-ink text-chalk overflow-x-hidden flex flex-col">
      <Navbar />

      <main className="flex-1">
        {/* Hero */}
        <section className="mx-auto grid max-w-6xl gap-12 px-4 pt-14 pb-20 md:grid-cols-[1.15fr_1fr] md:gap-16 md:px-8 md:pt-24 md:pb-28">
          <div className="flex flex-col justify-center">
            <p className="font-mono text-xs uppercase tracking-[0.18em] text-zinc-400 mb-6">
              Technik-Analyse für Kraftsport
            </p>
            <h1 className="font-display text-[56px] sm:text-[84px] lg:text-[104px] leading-[0.86] font-extrabold uppercase">
              Bessere Technik.
              <br />
              <span className="text-signal">Schnellere Ergebnisse.</span>
            </h1>
            <p className="mt-8 max-w-md text-base md:text-lg leading-relaxed text-zinc-300">
              Lade dein Trainings-Video hoch — und bekomme in Sekunden detailliertes Feedback zu deiner Technik.
            </p>
            <div className="mt-10 flex flex-col gap-4 sm:flex-row sm:items-center">
              <Link
                href={startHref}
                className="inline-flex items-center justify-center gap-2 rounded-md bg-signal px-7 py-3.5 text-base font-semibold text-ink hover:bg-signal-soft transition-colors"
              >
                {startLabel}
                <span aria-hidden>→</span>
              </Link>
              <Link
                href="/pricing"
                className="text-sm text-zinc-300 underline underline-offset-4 decoration-zinc-600 hover:text-chalk hover:decoration-chalk"
              >
                Preise ansehen
              </Link>
            </div>
            <p className="mt-6 font-mono text-xs text-zinc-500">3 Analysen pro Monat gratis · kein Abo nötig</p>
          </div>

          <ScoreSheet />
        </section>

        {/* Ablauf */}
        <section className="border-t border-line">
          <div className="mx-auto max-w-6xl px-4 py-16 md:px-8 md:py-24">
            <div className="mb-10 flex items-baseline justify-between gap-6">
              <h2 className="font-display text-4xl md:text-6xl font-extrabold uppercase leading-none">In 3 Schritten</h2>
              <p className="hidden md:block font-mono text-xs uppercase tracking-wider text-zinc-500">So funktioniert&apos;s</p>
            </div>
            <ol className="grid border-t border-line md:grid-cols-3">
              {STEPS.map((s, i) => (
                <li
                  key={s.n}
                  className={`border-b border-line py-8 md:border-b-0 md:py-10 ${i > 0 ? "md:border-l md:pl-8" : ""} ${i < 2 ? "md:pr-8" : ""}`}
                >
                  <p className="font-mono text-sm text-signal mb-6">{s.n}</p>
                  <h3 className="text-lg font-semibold text-chalk mb-2">{s.title}</h3>
                  <p className="text-sm leading-relaxed text-zinc-400">{s.text}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* Zahlen */}
        <section className="border-t border-line bg-surface">
          <dl className="mx-auto grid max-w-6xl grid-cols-3 px-4 md:px-8">
            {[
              { k: "20", v: "Übungen" },
              { k: "<30s", v: "bis zum Feedback" },
              { k: "0–100", v: "Technik-Score" },
            ].map((f, i) => (
              <div key={f.v} className={`py-10 md:py-14 ${i > 0 ? "border-l border-line pl-4 md:pl-8" : ""}`}>
                <dt className="sr-only">{f.v}</dt>
                <dd className="font-display text-4xl sm:text-6xl md:text-7xl font-extrabold leading-none tabular">{f.k}</dd>
                <p aria-hidden className="mt-3 font-mono text-[11px] md:text-xs uppercase tracking-wider text-zinc-500">
                  {f.v}
                </p>
              </div>
            ))}
          </dl>
        </section>

        {/* Warum */}
        <section className="border-t border-line">
          <div className="mx-auto grid max-w-6xl gap-10 px-4 py-16 md:grid-cols-[1fr_2fr] md:gap-16 md:px-8 md:py-24">
            <h2 className="font-display text-4xl md:text-6xl font-extrabold uppercase leading-[0.9]">
              Trainiere wie ein Profi.
              <br />
              <span className="text-zinc-500">Ohne Trainer.</span>
            </h2>
            <div className="divide-y divide-line border-y border-line">
              {REASONS.map((r) => (
                <div key={r.title} className="grid gap-2 py-6 sm:grid-cols-[13rem_1fr] sm:gap-8">
                  <h3 className="font-semibold text-chalk">{r.title}</h3>
                  <p className="text-sm leading-relaxed text-zinc-400">{r.text}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* CTA */}
        <section className="border-t border-line">
          <div className="mx-auto flex max-w-6xl flex-col gap-8 px-4 py-16 md:flex-row md:items-end md:justify-between md:px-8 md:py-24">
            <div>
              <h2 className="font-display text-5xl md:text-7xl font-extrabold uppercase leading-[0.88]">
                Bereit für
                <br />
                bessere Technik?
              </h2>
              <p className="mt-5 max-w-sm text-sm md:text-base text-zinc-400">
                Starte kostenlos mit 3 Video-Analysen pro Monat. Kein Abo nötig.
              </p>
            </div>
            <Link
              href={startHref}
              className="inline-flex items-center justify-center gap-2 self-start md:self-auto rounded-md bg-chalk px-8 py-4 text-base font-semibold text-ink hover:bg-white transition-colors"
            >
              {startLabel}
              <span aria-hidden>→</span>
            </Link>
          </div>
        </section>
      </main>

      <Footer />
    </div>
  );
}
