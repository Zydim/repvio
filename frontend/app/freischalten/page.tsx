"use client";

import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api } from "@/lib/api";

// Admin-Seite: wird über den Link in der Beta-Anfrage-Mail geöffnet.
// Freigeschaltet wird erst per Klick (nicht beim Öffnen), damit Mail-Scanner den Link nicht auslösen.
function Approve() {
  const params = useSearchParams();
  const email = params.get("email") ?? "";
  const sig = params.get("sig") ?? "";
  const [state, setState] = useState<"idle" | "loading" | "done" | "error">("idle");
  const [message, setMessage] = useState("");

  async function approve() {
    setState("loading");
    try {
      const res = await api.post("/auth/approve", { email, sig });
      setMessage(res.data.message);
      setState("done");
    } catch (err) {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setMessage(detail ?? "Freischalten fehlgeschlagen. Bitte versuche es noch einmal.");
      setState("error");
    }
  }

  if (!email || !sig) {
    return <p className="text-sm text-low">Der Link ist unvollständig. Öffne ihn bitte direkt aus der E-Mail.</p>;
  }

  return (
    <>
      <p className="text-sm text-zinc-400">Beta-Anfrage von</p>
      <p className="mt-1 break-all font-display text-3xl font-extrabold leading-tight md:text-4xl">{email}</p>

      {state === "done" ? (
        <p className="mt-8 border-l-2 border-good pl-4 text-sm text-good">{message}</p>
      ) : (
        <>
          <button
            onClick={approve}
            disabled={state === "loading"}
            className="mt-8 rounded-md bg-signal px-6 py-3 text-sm font-semibold text-ink transition-colors hover:bg-signal-soft disabled:opacity-40"
          >
            {state === "loading" ? "Wird freigeschaltet …" : "Zugang freischalten"}
          </button>
          {state === "error" && <p className="mt-4 border-l-2 border-low pl-4 text-sm text-low">{message}</p>}
        </>
      )}
    </>
  );
}

export default function FreischaltenPage() {
  return (
    <div className="min-h-screen bg-ink text-chalk">
      <main className="mx-auto max-w-xl px-4 py-16 md:py-24">
        <p className="mb-10 font-display text-2xl font-extrabold uppercase">Repvio</p>
        <Suspense fallback={null}>
          <Approve />
        </Suspense>
      </main>
    </div>
  );
}
