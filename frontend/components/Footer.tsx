import Link from "next/link";

const LINKS = [
  { href: "/kuendigen", label: "Verträge hier kündigen" },
  { href: "/impressum", label: "Impressum" },
  { href: "/datenschutz", label: "Datenschutz" },
  { href: "/agb", label: "AGB" },
];

export default function Footer() {
  return (
    <footer className="mt-auto border-t border-line">
      <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-8 md:flex-row md:items-end md:justify-between md:px-8">
        <div>
          <p className="font-display text-xl font-extrabold uppercase text-chalk">Repvio</p>
          <p className="mt-1 text-xs text-zinc-500">
            Technik-Analyse für Kraftsport · Kein Ersatz für medizinische Beratung
          </p>
        </div>
        <div className="flex flex-col gap-3 md:items-end">
          <div className="flex flex-wrap gap-x-6 gap-y-2">
            {LINKS.map((l) => (
              <Link key={l.href} href={l.href} className="text-sm text-zinc-400 hover:text-chalk transition-colors">
                {l.label}
              </Link>
            ))}
          </div>
          <p className="font-mono text-[11px] text-zinc-600">© 2026 Repvio</p>
        </div>
      </div>
    </footer>
  );
}
