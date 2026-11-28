"use client";

import { useEffect, useState } from "react";
import { useSession } from "next-auth/react";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import { cancelRequest, cancelSubscription, getUserPlan } from "@/lib/api";

const PAID = ["pro", "elite"];

function errorDetail(err: unknown, fallback: string) {
  return (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail || fallback;
}

export default function KuendigenPage() {
  const { data: session, status } = useSession();
  const userEmail = session?.user?.email ?? "";
  const [plan, setPlan] = useState<string | null>(null);
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [note, setNote] = useState("");
  const [loading, setLoading] = useState(false);
  const [done, setDone] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!userEmail) return;
    setEmail(userEmail);
    getUserPlan(userEmail)
      .then((d) => setPlan(d.plan))
      .catch(() => setPlan(null));
  }, [userEmail]);

  const canCancelDirectly = !!userEmail && plan !== null && PAID.includes(plan);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = canCancelDirectly ? await cancelSubscription() : await cancelRequest(email, name, note);
      setDone(res.message);
    } catch (err) {
      setError(errorDetail(err, "Die Kündigung konnte nicht übermittelt werden. Bitte schreib an repvio.app@gmail.com."));
    } finally {
      setLoading(false);
    }
  }

  const inputCls =
    "w-full bg-zinc-900 border border-zinc-800 rounded-lg px-3 py-2.5 text-sm text-white placeholder-zinc-600 focus:outline-none focus:border-zinc-600";

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100 flex flex-col">
      <Navbar />

      <main className="max-w-xl mx-auto px-4 md:px-6 py-10 flex-1 w-full">
        <h1 className="text-2xl font-bold mb-2">Vertrag kündigen</h1>
        <p className="text-sm text-zinc-400 mb-8">
          Hier kannst du dein Repvio-Abo kündigen. Du kannst deinen Plan bis zum Ende des bereits bezahlten
          Zeitraums weiter nutzen, danach wird nichts mehr abgebucht.
        </p>

        {done ? (
          <div className="bg-emerald-950/50 border border-emerald-800 rounded-xl px-4 py-4">
            <p className="text-emerald-300 text-sm">{done}</p>
          </div>
        ) : status === "loading" ? null : (
          <form onSubmit={submit} className="space-y-4">
            {canCancelDirectly ? (
              <div className="bg-white/3 border border-white/8 rounded-xl p-4 text-sm">
                <p className="text-zinc-400">Angemeldet als</p>
                <p className="font-medium">{userEmail}</p>
                <p className="text-zinc-400 mt-2">
                  Zu kündigender Vertrag: <span className="text-white">Repvio {plan === "elite" ? "Elite" : "Pro"}</span>
                </p>
              </div>
            ) : (
              <>
                {userEmail && plan && !PAID.includes(plan) && (
                  <p className="text-sm text-zinc-400">
                    Für dein Konto ist kein kostenpflichtiges Abo aktiv. Falls du ein Abo mit einer anderen
                    E-Mail-Adresse hast, gib diese unten an.
                  </p>
                )}
                <div>
                  <label htmlFor="email" className="block text-xs text-zinc-400 mb-1">
                    E-Mail-Adresse deines Repvio-Kontos *
                  </label>
                  <input id="email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className={inputCls} />
                </div>
                <div>
                  <label htmlFor="name" className="block text-xs text-zinc-400 mb-1">Name (optional)</label>
                  <input id="name" type="text" value={name} onChange={(e) => setName(e.target.value)} className={inputCls} />
                </div>
                <div>
                  <label htmlFor="note" className="block text-xs text-zinc-400 mb-1">
                    Nachricht (optional, z. B. gewünschter Kündigungszeitpunkt)
                  </label>
                  <textarea id="note" rows={3} value={note} onChange={(e) => setNote(e.target.value)} className={inputCls} />
                </div>
                <p className="text-xs text-zinc-500">
                  Du erhältst sofort eine Eingangsbestätigung per E-Mail. Wir bearbeiten die Kündigung umgehend und
                  bestätigen dir das Enddatum. Schneller geht es, wenn du dich anmeldest — dann wird sofort gekündigt.
                </p>
              </>
            )}

            {error && <p className="text-sm text-red-400">{error}</p>}

            <button
              type="submit"
              disabled={loading}
              className="w-full py-3 rounded-xl text-sm font-semibold bg-white text-zinc-950 hover:bg-zinc-200 transition-colors disabled:opacity-40"
            >
              {loading ? "Wird übermittelt..." : "Jetzt kündigen"}
            </button>
          </form>
        )}
      </main>

      <Footer />
    </div>
  );
}
