import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Preise",
  description: "Free, Pro und Elite im Vergleich – monatlich kündbar.",
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
