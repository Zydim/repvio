import CredentialsProvider from "next-auth/providers/credentials";
import GoogleProvider from "next-auth/providers/google";
import type { NextAuthOptions } from "next-auth";
import { createBackendToken } from "@/lib/backendToken";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export const authOptions: NextAuthOptions = {
  providers: [
    GoogleProvider({
      clientId: process.env.GOOGLE_CLIENT_ID ?? "",
      clientSecret: process.env.GOOGLE_CLIENT_SECRET ?? "",
    }),
    CredentialsProvider({
      name: "Credentials",
      credentials: {
        email: { label: "Email", type: "email" },
        password: { label: "Passwort", type: "password" },
      },
      async authorize(credentials) {
        if (!credentials?.email || !credentials?.password) return null;
        try {
          const res = await fetch(`${API_URL}/auth/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              email: credentials.email,
              password: credentials.password,
            }),
          });
          if (res.status === 403) {
            // z. B. „noch nicht freigeschaltet“ oder „E-Mail nicht bestätigt“ – Text an die Login-Seite geben
            const body = await res.json().catch(() => ({}));
            throw new Error(body?.detail ?? "Anmeldung nicht möglich.");
          }
          if (!res.ok) return null;
          const user = await res.json();
          return { id: user.email, email: user.email, name: user.email };
        } catch (err) {
          if (err instanceof Error && err.message) throw err;
          return null;
        }
      },
    }),
  ],
  callbacks: {
    async signIn({ user, account }) {
      if (account?.provider !== "google") return true; // Credentials prüft das Backend in authorize()
      if (!user.email) return "/login?error=google";
      try {
        const res = await fetch(`${API_URL}/auth/social-login`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            email: user.email,
            name: user.name ?? "",
            provider: "google",
            user_token: createBackendToken(user.email) ?? "",
          }),
        });
        if (!res.ok) return "/login?error=google";
        const data = await res.json();
        // Geschlossene Beta: ohne Freischaltung keine Sitzung, sondern Warteliste
        return data.approved ? true : "/warteliste";
      } catch {
        return "/login?error=google";
      }
    },
    async session({ session, token }) {
      if (token?.email) {
        session.user = { ...session.user, email: token.email as string };
      }
      return session;
    },
    async jwt({ token, user }) {
      if (user?.email) {
        token.email = user.email;
      }
      return token;
    },
  },
  pages: {
    signIn: "/login",
  },
  session: { strategy: "jwt" },
  secret: process.env.NEXTAUTH_SECRET,
};
