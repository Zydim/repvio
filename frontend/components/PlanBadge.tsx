"use client";

import { useEffect, useState } from "react";
import { useSession } from "next-auth/react";
import Link from "next/link";
import { getUserPlan } from "@/lib/api";

export const PLAN_STYLES: Record<string, { label: string; classes: string }> = {
  free: { label: "Free", classes: "border-line text-zinc-400" },
  beta: { label: "Beta", classes: "border-signal/40 text-signal-soft" },
  pro: { label: "Pro", classes: "border-zinc-500 text-chalk" },
  elite: { label: "Elite", classes: "border-signal bg-signal text-ink" },
};

const base = "inline-flex items-center border px-2 py-0.5 font-mono text-[11px] font-medium uppercase tracking-wider";

export default function PlanBadge() {
  const { data: session } = useSession();
  const [plan, setPlan] = useState<string | null>(null);

  useEffect(() => {
    if (!session?.user?.email) return;
    getUserPlan(session.user.email)
      .then((data) => setPlan(data.plan))
      .catch(() => {});
  }, [session?.user?.email]);

  if (!plan) return null;

  const style = PLAN_STYLES[plan] || PLAN_STYLES.free;

  if (plan === "beta") {
    return <span className={`${base} ${style.classes}`}>{style.label}</span>;
  }

  return (
    <Link
      href="/pricing"
      className={`${base} ${style.classes} transition-opacity hover:opacity-80`}
      aria-label={`Plan: ${style.label} – Preise ansehen`}
    >
      {style.label}
    </Link>
  );
}
