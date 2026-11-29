"use client";

import { useEffect, useState } from "react";
import { useSession, signOut } from "next-auth/react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import { getUserPlan, cancelSubscription, deleteAccount, UserPlan } from "@/lib/api";

const PLAN_INFO: Record<string, { label: string; limit: number }> = {
  free: { label: "Free", limit: 3 },
  beta: { label: "Beta", limit: 10 },
  pro: { label: "Pro", limit: 30 },
  elite: { label: "Elite", limit: 100 },
};

function errorDetail(err: unknown) {
  return (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
}

function UsageMeter({ used, limit }: { used: number; limit: number }) {
  // Höchstens 30 Striche – bei Elite steht ein Strich für mehrere Analysen
  const segments = Math.min(limit, 30);
  const filled = Math.min(segments, Math.round((used / limit) * segments));
  const ratio = used / limit;
  const fill = ratio >= 1 ? "bg-low" : ratio >= 0.8 ? "bg-mid" : "bg-chalk";
  return (
    <div
      className="flex gap-[3px]"
      role="meter"
      aria-label="Analysen diesen Monat"
      aria-valuemin={0}
      aria-valuemax={limit}
      aria-valuenow={used}
    >
      {Array.from({ length: segments }).map((_, i) => (
        <span key={i} className={`h-3 flex-1 ${i < filled ? fill : "bg-zinc-800"}`} />
      ))}
    </div>
  );
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <section className="grid gap-4 border-b border-line py-7 md:grid-cols-[12rem_1fr] md:gap-10">
      <h2 className="text-sm font-semibold text-zinc-400">{label}</h2>
      <div>{children}</div>
    </section>
  );
}

export default function AccountPage() {
  const { data: session, status } = useSession();
  const router = useRouter();
  const [planData, setPlanData] = useState<UserPlan | null>(null);
  const [cancelLoading, setCancelLoading] = useState(false);
  const [deleteLoading, setDeleteLoading] = useState(false);
  const [message, setMessage] = useState<{ text: string; ok: boolean } | null>(null);

  useEffect(() => {
    if (status === "unauthenticated") router.push("/login");
  }, [status, router]);

  useEffect(() => {
    if (!session?.user?.email) return;
    getUserPlan(session.user.email).then(setPlanData).catch(() => {});
  }, [session?.user?.email]);

  if (status === "loading" || !planData) {
    return <div className="min-h-screen bg-ink" />;
  }

  const plan = planData.plan;
  const used = planData.analyses_this_month;
  const info = PLAN_INFO[plan] || PLAN_INFO.free;
  const isPaid = plan === "pro" || plan === "elite";
  const pending = planData.pending_plan ? PLAN_INFO[planData.pending_plan] : null;
  const pendingDate = planData.pending_plan_at
    ? new Date(planData.pending_plan_at).toLocaleDateString("de-DE", { day: "2-digit", month: "long", year: "numeric" })
    : null;
  const left = Math.max(0, info.limit - used);
  const isTeamAccount = (session?.user?.email ?? "").toLowerCase().endsWith("@repvio.app");

  async function handleCancel() {
    if (!confirm("Abo jetzt kündigen? Du kannst deinen Plan bis zum Ende des bezahlten Zeitraums weiter nutzen.")) return;
    setCancelLoading(true);
    try {
      const res = await cancelSubscription();
      setMessage({ text: res.message, ok: true });
    } catch (err) {
      setMessage({ text: errorDetail(err) || "Kündigung fehlgeschlagen. Schreib uns an repvio.app@gmail.com", ok: false });
    } finally {
      setCancelLoading(false);
    }
  }

  async function handleDelete() {
    const typed = prompt(
      "Konto und alle Analysen dauerhaft löschen? Das kann nicht rückgängig gemacht werden.\n\nTippe LÖSCHEN zur Bestätigung:"
    );
    if (typed?.trim().toUpperCase() !== "LÖSCHEN") return;
    setDeleteLoading(true);
    try {
      await deleteAccount();
      signOut({ callbackUrl: "/" });
    } catch (err) {
      setMessage({ text: errorDetail(err) || "Löschen fehlgeschlagen. Bitte versuche es noch einmal.", ok: false });
      setDeleteLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-ink text-chalk flex flex-col">
      <Navbar />

      <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-10 md:px-8 md:py-14">
        <h1 className="font-display text-5xl font-extrabold uppercase leading-[0.9] md:text-7xl">Account</h1>
        <p className="mt-3 truncate text-sm text-zinc-400">{session?.user?.email}</p>

        {message && (
          <p
            role="status"
            className={`mt-8 border-l-2 pl-4 text-sm ${message.ok ? "border-good text-good" : "border-low text-low"}`}
          >
            {message.text}
          </p>
        )}

        <div className="mt-10 border-t border-line">
          {/* Plan + Nutzung */}
          <Row label="Plan">
            <div className="flex flex-wrap items-end justify-between gap-4">
              <div>
                <p className="font-display text-6xl font-extrabold uppercase leading-[0.85]">
                  {info.label}
                  {plan === "elite" && <span className="ml-2 inline-block h-3 w-3 bg-signal align-top" aria-hidden />}
                </p>
                <p className="mt-2 text-sm text-zinc-400">{info.limit} Analysen pro Monat</p>
              </div>
              {plan === "free" && (
                <Link
                  href="/pricing"
                  className="rounded-md bg-signal px-5 py-2.5 text-sm font-semibold text-ink hover:bg-signal-soft transition-colors"
                >
                  Upgraden
                </Link>
              )}
              {isPaid && (
                <Link href="/pricing" className="text-sm text-zinc-300 underline decoration-zinc-600 underline-offset-4 hover:text-chalk">
                  Plan wechseln
                </Link>
              )}
            </div>

            {pending && pendingDate && (
              <p className="mt-4 border-l-2 border-mid pl-4 text-sm text-zinc-300">
                Ab dem {pendingDate} wechselst du zu <strong className="text-chalk">{pending.label}</strong>.
              </p>
            )}
          </Row>

          <Row label="Diesen Monat">
            <div className="mb-3 flex items-baseline justify-between">
              <p className="font-mono text-sm tabular">
                <span className="text-xl font-semibold text-chalk">{used}</span>
                <span className="text-zinc-500"> / {info.limit} genutzt</span>
              </p>
              <p className="font-mono text-xs text-zinc-400 tabular">{left} übrig</p>
            </div>
            <UsageMeter used={used} limit={info.limit} />
            {left === 0 && (
              <p className="mt-3 text-sm text-zinc-400">
                Dein Kontingent ist aufgebraucht. Es setzt sich zum Monatsanfang zurück
                {plan !== "elite" && plan !== "beta" && (
                  <>
                    {" "}
                    oder du{" "}
                    <Link href="/pricing" className="text-chalk underline underline-offset-4">
                      wechselst den Plan
                    </Link>
                  </>
                )}
                .
              </p>
            )}
          </Row>

          {/* Abo kündigen */}
          {isPaid && (
            <Row label="Abonnement">
              <p className="max-w-md text-sm text-zinc-300">
                Nach der Kündigung läuft dein Abo bis zum Ende des bezahlten Zeitraums weiter und wird dann nicht verlängert.
              </p>
              <button
                onClick={handleCancel}
                disabled={cancelLoading}
                className="mt-4 rounded-md border border-zinc-600 px-4 py-2 text-sm font-medium text-chalk transition-colors hover:border-chalk disabled:opacity-40"
              >
                {cancelLoading ? "Wird gekündigt …" : "Abo kündigen"}
              </button>
            </Row>
          )}

          {/* Konto löschen */}
          <Row label="Konto löschen">
            <p className="max-w-md text-sm text-zinc-300">
              {isTeamAccount
                ? "Testkonten können nicht selbst gelöscht werden. Schreib uns an repvio.app@gmail.com."
                : "Dein Konto und alle Analysen werden dauerhaft gelöscht. Ein laufendes Abo endet dabei sofort."}
            </p>
            {!isTeamAccount && (
              <button
                onClick={handleDelete}
                disabled={deleteLoading}
                className="mt-4 rounded-md border border-low/50 px-4 py-2 text-sm font-medium text-low transition-colors hover:border-low hover:bg-low/10 disabled:opacity-40"
              >
                {deleteLoading ? "Wird gelöscht …" : "Konto dauerhaft löschen"}
              </button>
            )}
          </Row>
        </div>

        <button
          onClick={() => signOut({ callbackUrl: "/" })}
          className="mt-8 text-sm text-zinc-400 underline decoration-zinc-700 underline-offset-4 hover:text-chalk"
        >
          Abmelden
        </button>
      </main>

      <Footer />
    </div>
  );
}
