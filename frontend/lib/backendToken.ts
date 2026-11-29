import crypto from "crypto";

/** Signiertes Kurzzeit-Token für das Backend: `{timestamp}:{hmac(email:timestamp)}`. Nur serverseitig nutzen. */
export function createBackendToken(email: string): string | null {
  const secret = process.env.BACKEND_SECRET;
  if (!secret) return null;
  const timestamp = Date.now().toString();
  const sig = crypto.createHmac("sha256", secret).update(`${email}:${timestamp}`).digest("hex");
  return `${timestamp}:${sig}`;
}
