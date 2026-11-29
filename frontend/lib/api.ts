import axios from "axios";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export const api = axios.create({
  baseURL: API_URL,
});

export interface Correction {
  fehler: string;
  korrektur: string;
}

export interface Teilscores {
  haltung: number;
  gelenke: number;
  rom: number;
  bewegungsfluss: number;
  gesamteindruck: number;
}

export interface NaechsterSchritt {
  tipp: string;
  score_potenzial: string;
}

export interface FeedbackResult {
  exercise_detected?: string;
  score: number;
  teilscores?: Teilscores;
  overall: string;
  positives: string[];
  corrections: Correction[];
  verletzungsrisiko: string;
  cue: string;
  naechste_schritte: (NaechsterSchritt | string)[];
}

export interface AnalysisResponse {
  session_id: number;
  feedback: FeedbackResult;
  score: number;
  exercise_type: string;
  created_at: string;
}

export interface HistorySession {
  session_id: number;
  exercise_type: string;
  score: number;
  overall: string;
  created_at: string;
}

export interface SessionDetail {
  session_id: number;
  exercise_type: string;
  feedback: FeedbackResult;
  score: number;
  created_at: string;
}

// Token cache — tokens are valid for 5 min, we refresh after 4
let _tokenCache: { email: string; token: string; expiresAt: number } | null = null;

async function getBackendToken(): Promise<{ email: string; token: string }> {
  if (_tokenCache && Date.now() < _tokenCache.expiresAt) {
    return { email: _tokenCache.email, token: _tokenCache.token };
  }
  const res = await fetch("/api/auth-token");
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body?.error ?? `Auth-Token fehlgeschlagen (${res.status})`);
  }
  const data = await res.json();
  _tokenCache = { ...data, expiresAt: Date.now() + 4 * 60 * 1000 };
  return data;
}

export async function analyzeVideo(
  file: File,
  exerciseType: string,
  userEmail: string,
  muscleFocus?: string
): Promise<AnalysisResponse> {
  const { email, token } = await getBackendToken();

  const formData = new FormData();
  formData.append("video", file);
  formData.append("exercise_type", exerciseType);
  formData.append("user_email", email);
  formData.append("user_token", token);
  if (muscleFocus) formData.append("muscle_focus", muscleFocus);

  const response = await api.post<AnalysisResponse>("/analyze", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return response.data;
}

export async function getHistory(email: string): Promise<HistorySession[]> {
  const { email: verifiedEmail, token } = await getBackendToken();
  const response = await api.get<HistorySession[]>("/history", {
    params: { email: verifiedEmail, user_token: token },
  });
  return response.data;
}

export async function getSession(sessionId: number): Promise<SessionDetail> {
  const { email, token } = await getBackendToken();
  const response = await api.get<SessionDetail>(`/history/${sessionId}`, {
    params: { email, user_token: token },
  });
  return response.data;
}

export async function rateAnalysis(sessionId: number, helpful: boolean, scoreRating?: string | null): Promise<void> {
  const { email, token } = await getBackendToken();
  await api.post("/feedback", {
    email,
    user_token: token,
    session_id: sessionId,
    helpful,
    score_rating: scoreRating ?? null,
  });
}

// Payment
export interface UserPlan {
  plan: string;
  analyses_this_month: number;
  pending_plan?: string | null;
  pending_plan_at?: string | null;
}

export async function getUserPlan(email: string): Promise<UserPlan> {
  const response = await api.get<UserPlan>("/payment/user-plan", {
    params: { email },
  });
  return response.data;
}

export async function verifyCheckoutSession(
  sessionId: string
): Promise<{ status: string; plan?: string }> {
  const response = await api.post("/payment/verify-session", null, {
    params: { session_id: sessionId },
  });
  return response.data;
}

// Auth
export async function forgotPassword(email: string): Promise<{ message: string }> {
  const response = await api.post("/auth/forgot-password", { email });
  return response.data;
}

export async function resetPassword(token: string, password: string): Promise<{ message: string }> {
  const response = await api.post("/auth/reset-password", { token, password });
  return response.data;
}

// Kündigung ohne Login (öffentliches Formular, § 312k BGB)
export async function cancelRequest(email: string, name: string, note: string): Promise<{ message: string }> {
  const response = await api.post("/payment/cancel-request", { email, name, note });
  return response.data;
}

// eslint-disable-next-line @typescript-eslint/no-unused-vars
export async function cancelSubscription(_email?: string): Promise<{ message: string; end_date: string | null }> {
  // E-Mail kommt aus der eingeloggten Sitzung (signiert), nicht aus dem Aufrufer
  const { email, token } = await getBackendToken();
  const response = await api.post("/payment/cancel-subscription", { email, user_token: token });
  return response.data;
}

// Bestehendes Abo auf anderen Plan umstellen (kein zweites Abo)
export async function changePlan(
  plan: string
): Promise<{ plan: string; message: string; pending_plan: string | null; pending_plan_at: string | null }> {
  const { email, token } = await getBackendToken();
  const response = await api.post("/payment/change-plan", { email, user_token: token, plan });
  return response.data;
}

// Konto löschen — Nachweis über die eingeloggte Sitzung (funktioniert auch für Google-Nutzer)
export async function deleteAccount(): Promise<{ message: string }> {
  const { email, token } = await getBackendToken();
  const response = await api.post("/auth/delete-account", { email, user_token: token });
  return response.data;
}

export async function createCheckoutSession(
  email: string,
  plan: string
): Promise<{ url: string }> {
  const response = await api.post<{ url: string }>(
    "/payment/create-checkout-session",
    { email, plan }
  );
  return response.data;
}
