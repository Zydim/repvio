import type { Metadata } from "next";
import Link from "next/link";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";

export const metadata: Metadata = {
  title: "Warteliste",
  robots: { index: false, follow: false },
};

export default function WartelistePage() {
  return (
    <div className="min-h-screen bg-ink text-chalk flex flex-col">
      <Navbar />
      <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-16 md:px-8 md:py-24">
        <h1 className="font-display text-5xl font-extrabold uppercase leading-[0.9] md:text-7xl">
          Du stehst auf
          <br />
          der Warteliste
        </h1>
        <p className="mt-8 max-w-md text-base leading-relaxed text-zinc-300">
          Repvio ist gerade in einer geschlossenen Beta. Wir schalten neue Zugänge nach und nach von Hand frei,
          damit die Analysen für alle schnell und zuverlässig bleiben.
        </p>
        <p className="mt-4 max-w-md text-base leading-relaxed text-zinc-300">
          Sobald du freigeschaltet bist, bekommst du eine E-Mail. Danach meldest du dich einfach wieder mit Google an.
        </p>
        <div className="mt-10 flex flex-col gap-4 border-t border-line pt-8 sm:flex-row sm:items-center">
          <Link
            href="/"
            className="inline-flex items-center justify-center rounded-md bg-chalk px-5 py-2.5 text-sm font-semibold text-ink hover:bg-white transition-colors"
          >
            Zur Startseite
          </Link>
          <p className="text-sm text-zinc-400">
            Fragen? Schreib an{" "}
            <a href="mailto:repvio.app@gmail.com" className="text-chalk underline underline-offset-4">
              repvio.app@gmail.com
            </a>
          </p>
        </div>
      </main>
      <Footer />
    </div>
  );
}
