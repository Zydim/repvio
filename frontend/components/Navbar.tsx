"use client";

import { useState } from "react";
import { useSession, signOut } from "next-auth/react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Menu, X } from "lucide-react";
import PlanBadge from "@/components/PlanBadge";

function Wordmark() {
  return (
    <Link href="/" className="flex items-baseline gap-1.5 text-chalk" aria-label="Repvio Startseite">
      <span className="font-display text-[26px] leading-none font-extrabold uppercase tracking-tight">Repvio</span>
      <span className="h-2 w-2 bg-signal translate-y-[-2px]" aria-hidden />
    </Link>
  );
}

export default function Navbar() {
  const { data: session } = useSession();
  const isLoggedIn = !!session?.user;
  const [open, setOpen] = useState(false);
  const pathname = usePathname();

  const links = isLoggedIn
    ? [
        { href: "/analyze", label: "Analysieren" },
        { href: "/dashboard", label: "Verlauf" },
        { href: "/account", label: "Account" },
      ]
    : [{ href: "/pricing", label: "Preise" }];

  const linkCls = (href: string) =>
    `text-sm transition-colors ${pathname === href ? "text-chalk" : "text-zinc-400 hover:text-chalk"}`;

  return (
    <nav className="sticky top-0 z-50 border-b border-line bg-ink/92 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-4 md:px-8 h-16">
        <Wordmark />

        {/* Desktop */}
        <div className="hidden md:flex items-center gap-7">
          {links.map((l) => (
            <Link key={l.href} href={l.href} className={linkCls(l.href)}>
              {l.label}
            </Link>
          ))}
          {isLoggedIn && <PlanBadge />}
          {isLoggedIn ? (
            <button
              onClick={() => signOut({ callbackUrl: "/" })}
              className="text-sm text-zinc-500 hover:text-chalk transition-colors"
            >
              Abmelden
            </button>
          ) : (
            <>
              <Link href="/login" className={linkCls("/login")}>
                Anmelden
              </Link>
              <Link
                href="/login"
                className="text-sm font-semibold bg-chalk text-ink px-4 py-2 rounded-md hover:bg-white transition-colors"
              >
                Kostenlos starten
              </Link>
            </>
          )}
        </div>

        {/* Mobile */}
        <button
          onClick={() => setOpen(!open)}
          className="md:hidden -mr-2 p-2 text-zinc-300 hover:text-chalk"
          aria-label={open ? "Menü schließen" : "Menü öffnen"}
          aria-expanded={open}
          aria-controls="mobile-menu"
        >
          {open ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
        </button>
      </div>

      {open && (
        <div id="mobile-menu" className="md:hidden border-t border-line bg-ink px-4 pb-6 pt-2">
          {isLoggedIn && (
            <div className="py-3">
              <PlanBadge />
            </div>
          )}
          {[...links, ...(isLoggedIn ? [] : [{ href: "/login", label: "Anmelden" }])].map((l) => (
            <Link
              key={l.href}
              href={l.href}
              onClick={() => setOpen(false)}
              className="flex items-center justify-between border-b border-line py-4 font-display text-2xl font-bold uppercase text-chalk"
            >
              {l.label}
              <span className="text-signal text-base">→</span>
            </Link>
          ))}
          {isLoggedIn && (
            <button
              onClick={() => {
                setOpen(false);
                signOut({ callbackUrl: "/" });
              }}
              className="mt-4 text-sm text-zinc-500 hover:text-chalk"
            >
              Abmelden
            </button>
          )}
        </div>
      )}
    </nav>
  );
}
