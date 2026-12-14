"use client";

import { useState, useEffect, useRef, Suspense } from "react";
import { useSession } from "next-auth/react";
import { useSearchParams, useRouter } from "next/navigation";
import Link from "next/link";
import { Check, ArrowLeft } from "lucide-react";
import { createCheckoutSession, verifyCheckoutSession, getUserPlan, changePlan } from "@/lib/api";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";

const PLANS = [
  {
    id: "free",
    name: "Free",
    price: "0",
    period: "für immer",
    features: [
      "3 Video-Analysen / Monat",
      "Technik-Feedback mit Score",
      "Trainingshistorie",
    ],
    cta: "Kostenlos",
  },
  {
    id: "pro",
    name: "Pro",
    price: "5",
    period: "/ Monat",
    features: [
      "30 Video-Analysen / Monat",
      "Technik-Feedback mit Score",
      "Trainingshistorie",
    ],
    cta: "Pro wählen",
    popular: true,
    badge: "Gründerpreis",
    note: "Der Preis bleibt für dich, solange dein Abo läuft.",
  },
  {
    // Nicht mehr buchbar – wird nur Nutzern angezeigt, die Elite schon haben
    id: "elite",
    name: "Elite",
    price: "–",
    period: "bestehender Plan",
    legacy: true,
    features: [
      "100 Video-Analysen / Monat",
      "Technik-Feedback mit Score",
      "Trainingshistorie",
      "Früher Zugang zu neuen Features",
    ],
    cta: "Elite wählen",
  },
];

export default function PricingPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-zinc-950" />}>
      <PricingContent />
    </Suspense>
  );
}

function PricingContent() {
  const { data: session, update } = useSession();
  const searchParams = useSearchParams();
  const router = useRouter();
  const [loading, setLoading] = useState<string | null>(null);
  const [currentPlan, setCurrentPlan] = useState<string>("free");
  const [pendingPlan, setPendingPlan] = useState<string | null>(null);
  const [pendingPlanAt, setPendingPlanAt] = useState<string | null>(null);

  const success = searchParams.get("success");
  const canceled = searchParams.get("canceled");
  const sessionId = searchParams.get("session_id");
  const userEmail = session?.user?.email ?? "";
  const verified = useRef(false);

  // Fetch the user's current plan when session is available
  useEffect(() => {
    if (userEmail) {
      getUserPlan(userEmail)
        .then((data) => {
          setCurrentPlan(data.plan);
          setPendingPlan(data.pending_plan ?? null);
          setPendingPlanAt(data.pending_plan_at ?? null);
          if (data.plan === "beta") router.replace("/analyze");
        })
        .catch(() => setCurrentPlan("free"));
    }
  }, [userEmail]);

  useEffect(() => {
    if (success && sessionId && !verified.current) {
      verified.current = true;
      const tryVerify = (attempts = 0) => {
        verifyCheckoutSession(sessionId)
          .then(async () => {
            await update(); // Refresh NextAuth session
            if (userEmail) {
              getUserPlan(userEmail)
                .then((data) => setCurrentPlan(data.plan))
                .catch(() => {});
            }
            router.replace("/pricing"); // Remove URL params without reload loop
          })
          .catch(() => {
            if (attempts < 3) setTimeout(() => tryVerify(attempts + 1), 2000);
          });
      };
      tryVerify();
    }
  }, [success, sessionId]);

  const PAID_PLANS = ["pro", "elite"];
  const hasPaidPlan = PAID_PLANS.includes(currentPlan);
  const visiblePlans = PLANS.filter((p) => !("legacy" in p) || p.id === currentPlan);

  const pendingDate = pendingPlanAt
    ? new Date(pendingPlanAt.endsWith("Z") ? pendingPlanAt : pendingPlanAt + "Z").toLocaleDateString("de-DE")
    : "";

  async function handleChangePlan(plan: string, planName: string) {
    const isCancelPending = plan === currentPlan && !!pendingPlan;
    const isUpgrade = currentPlan === "pro" && plan === "elite";
    const ok = window.confirm(
      isCancelPending
        ? `Vorgemerkten Wechsel abbrechen? Du bleibst dauerhaft bei ${planName}.`
        : isUpgrade
        ? `Auf ${planName} upgraden? ${planName} gilt sofort, der anteilige Differenzbetrag für den laufenden Monat wird sofort abgebucht.`
        : `Zu ${planName} wechseln? Du behältst deinen aktuellen Plan bis zum Ende des bezahlten Zeitraums, danach gilt automatisch ${planName}.`
    );
    if (!ok) return;
    setLoading(plan);
    try {
      const res = await changePlan(plan);
      setCurrentPlan(res.plan);
      setPendingPlan(res.pending_plan);
      setPendingPlanAt(res.pending_plan_at);
      await update();
      alert(res.message);
    } catch (err: unknown) {
      const message =
        (err as { response?: { data?: { detail?: string } } })?.response?.data
          ?.detail || "Planwechsel fehlgeschlagen.";
      alert(message);
    } finally {
      setLoading(null);
    }
  }

  async function handleCheckout(plan: string) {
    if (!userEmail) {
      window.location.href = "/login";
      return;
    }
    setLoading(plan);
    try {
      const { url } = await createCheckoutSession(userEmail, plan);
      if (url) window.location.href = url;
    } catch (err: unknown) {
      const message =
        (err as { response?: { data?: { detail?: string } } })?.response?.data
          ?.detail || "Fehler beim Erstellen der Checkout-Session.";
      alert(message);
    } finally {
      setLoading(null);
    }
  }

  const statusBox = "py-3 rounded-md text-center text-sm border";

  return (
    <div className="min-h-screen bg-ink flex flex-col">
      <Navbar />

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-10 md:px-8 md:py-16">
        {success && (
          <div className="mb-8 border-l-2 border-good bg-good/10 px-5 py-4">
            <p className="font-medium text-good">Zahlung erfolgreich — dein Plan wurde aktualisiert.</p>
            <Link href="/analyze" className="mt-1 inline-block text-sm text-chalk underline underline-offset-4">
              Jetzt analysieren
            </Link>
          </div>
        )}
        {canceled && (
          <div className="mb-8 border-l-2 border-mid bg-mid/10 px-5 py-4">
            <p className="text-mid">Zahlung abgebrochen. Du kannst es jederzeit erneut versuchen.</p>
          </div>
        )}

        <div className="mb-12 grid gap-6 md:grid-cols-[1fr_auto] md:items-end">
          <div>
            <p className="font-mono text-xs uppercase tracking-[0.18em] text-zinc-500 mb-3">Preise</p>
            <h1 className="font-display text-5xl md:text-7xl font-extrabold uppercase leading-[0.88]">
              Wähle deinen
              <br />
              Plan
            </h1>
            <p className="mt-5 text-zinc-400 md:text-lg">Mehr Analysen, bessere Technik, schnellere Fortschritte.</p>
          </div>
        </div>

        <div className={`grid border border-line ${visiblePlans.length === 3 ? "md:grid-cols-3" : "md:grid-cols-2 max-w-4xl"}`}>
          {visiblePlans.map((plan, idx) => (
            <div
              key={plan.id}
              className={`relative flex flex-col p-6 md:p-8 ${idx > 0 ? "border-t border-line md:border-t-0 md:border-l" : ""} ${
                plan.popular ? "bg-surface" : ""
              }`}
            >
              {plan.popular && <span className="absolute inset-x-0 top-0 h-[3px] bg-signal" aria-hidden />}

              <div className="mb-8">
                <div className="mb-6 flex items-center justify-between">
                  <h3 className="font-display text-3xl font-extrabold uppercase text-chalk">{plan.name}</h3>
                  {"badge" in plan && (
                    <span className="font-mono text-[11px] uppercase tracking-wider text-signal">{plan.badge}</span>
                  )}
                </div>
                <p className="flex items-baseline gap-2">
                  <span className="font-display text-6xl font-extrabold text-chalk tabular">{plan.price}</span>
                  <span className="text-zinc-400">
                    {"legacy" in plan ? plan.period : `€ ${plan.period}`}
                  </span>
                </p>
                {"note" in plan && <p className="mt-3 text-sm text-zinc-400">{plan.note}</p>}
              </div>

              <ul className="mb-8 flex-1 divide-y divide-line border-y border-line">
                {plan.features.map((feature) => (
                  <li key={feature} className="flex items-start gap-3 py-2.5 text-sm text-zinc-300">
                    <Check className="mt-0.5 h-4 w-4 shrink-0 text-signal" />
                    {feature}
                  </li>
                ))}
              </ul>

              {plan.id === currentPlan && pendingPlan ? (
                <div className="space-y-2">
                  <div className={`${statusBox} border-line text-zinc-400`}>Aktueller Plan · bis {pendingDate}</div>
                  <button
                    onClick={() => handleChangePlan(plan.id, plan.name)}
                    disabled={loading !== null}
                    className="w-full py-2 text-sm text-zinc-300 underline underline-offset-4 hover:text-chalk disabled:opacity-40"
                  >
                    {loading === plan.id ? "Wird abgebrochen…" : "Wechsel abbrechen & behalten"}
                  </button>
                </div>
              ) : plan.id === currentPlan ? (
                <div className={`${statusBox} border-line text-zinc-400`}>Aktueller Plan</div>
              ) : plan.id === pendingPlan ? (
                <div className={`${statusBox} border-good/50 text-good`}>Vorgemerkt ab {pendingDate}</div>
              ) : plan.id === "free" ? (
                <div className={`${statusBox} border-line text-zinc-500`}>{plan.cta}</div>
              ) : (
                <button
                  onClick={() => (hasPaidPlan ? handleChangePlan(plan.id, plan.name) : handleCheckout(plan.id))}
                  disabled={loading !== null}
                  className={`w-full rounded-md py-3 text-sm font-semibold transition-colors disabled:opacity-40 ${
                    plan.popular
                      ? "bg-signal text-ink hover:bg-signal-soft"
                      : "border border-zinc-600 text-chalk hover:border-chalk"
                  }`}
                >
                  {loading === plan.id
                    ? hasPaidPlan
                      ? "Wird umgestellt…"
                      : "Weiterleitung…"
                    : hasPaidPlan
                    ? `Zu ${plan.name} wechseln`
                    : plan.cta}
                </button>
              )}
            </div>
          ))}
        </div>

        <p className="mt-6 font-mono text-xs text-zinc-500">
          Monatlich kündbar · Karte, PayPal, SEPA, Apple Pay und Google Pay
        </p>

        <div className="mt-10">
          <Link href="/analyze" className="inline-flex items-center gap-1 text-sm text-zinc-400 hover:text-chalk">
            <ArrowLeft className="h-3 w-3" />
            Zurück zur Analyse
          </Link>
        </div>
      </main>

      <Footer />
    </div>
  );
}
