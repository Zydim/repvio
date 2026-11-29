import { getServerSession } from "next-auth";
import { authOptions } from "@/app/api/auth/authOptions";
import { createBackendToken } from "@/lib/backendToken";

export async function GET() {
  const session = await getServerSession(authOptions);
  if (!session?.user?.email) {
    return Response.json({ error: "Nicht angemeldet" }, { status: 401 });
  }

  const email = session.user.email;
  const token = createBackendToken(email);
  if (!token) {
    console.error("[auth-token] BACKEND_SECRET ist nicht gesetzt!");
    return Response.json({ error: "Server-Konfigurationsfehler (BACKEND_SECRET fehlt)" }, { status: 500 });
  }

  return Response.json({ email, token });
}
