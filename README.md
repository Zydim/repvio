# Repvio

KI-Technik-Analyse für Krafttraining – **[repvio.app](https://repvio.app)**

Nutzer laden ein kurzes Satz-Video hoch, Repvio wählt automatisch die aussagekräftigsten Momente (Start, Umkehrpunkte, Ende) und bewertet die Technik mit Claude Vision: Score von 0–100, fünf Teilbewertungen, konkrete Fehler mit Korrektur und ein nächster Schritt.

Aktuell in der **Beta-Phase**.

## Wie die Bewertung funktioniert

Der Score wird nicht frei von der KI geschätzt, sondern im Code berechnet:

1. **Bildauswahl** – aus dem Video werden die Frames mit der größten Abweichung von der Startposition gewählt (Umkehrpunkte), plus Anfang, Ende und zeitlich verteilte Füllbilder.
2. **Fehlerkatalog** – pro Übung gibt es eine feste Liste typischer Fehler ([`fehlerkatalog.py`](backend/services/fehlerkatalog.py)). Claude wählt nur aus dieser Liste und gibt an, ob ein Fehler **eindeutig** sichtbar oder nur **vermutet** ist.
3. **Abzugssystem** – jede der 5 Kategorien startet bei 20 Punkten. Nur eindeutige Fehler ziehen ab:

   | Schwere    | Abzug |
   |------------|-------|
   | Leicht     | −3    |
   | Technisch  | −6    |
   | Kritisch   | −12   |

   Kleine Beobachtungen ohne echten Fehler zählen als **Feinschliff** (−1, max. −3). Der Höchstwert ist 99 – perfekt gibt es nicht.
4. **Nicht beurteilbar** – ist das Video zu dunkel, zu kurz oder aus einem unbrauchbaren Winkel, gibt es keinen Score und die Analyse wird nicht aufs Kontingent angerechnet.
5. **Falsche Übung** – passt das Video nicht zur gewählten Übung, wird der Score auf 30 begrenzt.

Kategorien: Haltung & Wirbelsäule · Gelenkstellungen · Bewegungsumfang · Bewegungsfluss · Gesamteindruck.

## Unterstützte Übungen (20)

Bankdrücken, Schrägbankdrücken, Dips, Klimmzüge, Chin-Ups, Muscle-Ups,
Kniebeuge, Front Squat, Zercher Squat, Kreuzheben, Rumänisches Kreuzheben,
Hip Thrust, Bulgarian Split Squat, Ausfallschritte, Step Up Kabelzug,
Schulterpress Kurzhantel, Seitheben Kabelturm, Face Pulls Kabelturm,
Rudern Kabelzug, Hammer Curls

Vor dem Upload zeigt die App pro Übung eine Skizze, wo das Handy stehen soll ([`CameraGuide.tsx`](frontend/components/CameraGuide.tsx)).

## Tech-Stack

| Bereich   | Technologie                                              |
|-----------|----------------------------------------------------------|
| Frontend  | Next.js 16 (App Router), TypeScript, Tailwind CSS v4     |
| Backend   | FastAPI, Python 3.13, SQLAlchemy, ffmpeg, Pillow         |
| KI        | Claude Sonnet (Vision, Structured Output, Prompt Caching)|
| Datenbank | PostgreSQL (Railway), SQLite lokal                       |
| Auth      | NextAuth (E-Mail/Passwort + Google)                      |
| Zahlung   | Stripe (Abos, Webhooks)                                  |
| E-Mail    | Resend                                                   |
| Hosting   | Vercel (Frontend), Railway (Backend + DB)                |

## Pläne

| Plan  | Analysen / Monat | Preis                    |
|-------|------------------|--------------------------|
| Free  | 3                | 0 €                      |
| Pro   | 30               | 5 € / Monat (Gründerpreis) |
| Beta  | 10               | manuell vergeben         |
| Elite | 100              | nicht mehr buchbar, bestehende Abos laufen weiter |

Limits: `PLAN_LIMITS` in [`models/database.py`](backend/models/database.py). Buchbare Pläne: `BOOKABLE_PLANS` in [`routers/payment.py`](backend/routers/payment.py).

## Projektstruktur

```
z-coach/
├── backend/
│   ├── main.py                    # FastAPI-App
│   ├── routers/
│   │   ├── analysis.py            # Upload, Analyse, Kontingent
│   │   ├── auth.py                # Registrierung, Login, Freischaltung
│   │   ├── history.py             # Verlauf
│   │   └── payment.py             # Stripe Checkout, Planwechsel, Webhooks
│   ├── services/
│   │   ├── claude_service.py      # Bildauswahl, Prompt, Score-Berechnung
│   │   ├── fehlerkatalog.py       # Fehler pro Übung mit Abzugspunkten
│   │   └── email_service.py       # Mails über Resend
│   ├── models/database.py         # SQLAlchemy-Modelle, Plan-Limits
│   └── utils/auth.py
└── frontend/
    ├── app/                       # Seiten: analyze, dashboard, pricing, account, …
    ├── components/
    │   ├── CameraGuide.tsx        # Filmhinweis mit Skizze pro Übung
    │   ├── FeedbackCard.tsx       # Analyse-Ergebnis
    │   ├── VideoUploader.tsx      # Upload + Handykamera
    │   ├── TickScore.tsx          # Score-Anzeige
    │   ├── HistoryTable.tsx
    │   └── ProgressChart.tsx
    └── lib/api.ts                 # API-Client
```

## Lokales Setup

Voraussetzungen: Python 3.13, Node.js 20+, ffmpeg (`brew install ffmpeg` bzw. `sudo apt install ffmpeg`), ein Anthropic API Key.

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

`backend/.env`:

```env
ANTHROPIC_API_KEY=sk-ant-...
DATABASE_URL=sqlite:///./repvio.db
BACKEND_SECRET=gleicher-wert-wie-im-frontend
CORS_ORIGIN=http://localhost:3000
REGISTRATION_OPEN=true
BETA_APPROVAL=false

# optional
STRIPE_SECRET_KEY=sk_test_...
STRIPE_WEBHOOK_SECRET=whsec_...
STRIPE_PRICE_PRO=price_...
RESEND_API_KEY=re_...
EMAIL_FROM=Repvio <noreply@example.com>
SUPPORT_EMAIL=support@example.com
```

```bash
uvicorn main:app --reload --port 8000
```

Prüfen: <http://localhost:8000/> → `{"status":"ok", ...}`

### Frontend

```bash
cd frontend
npm install
```

`frontend/.env.local`:

```env
NEXTAUTH_URL=http://localhost:3000
NEXTAUTH_SECRET=beliebiger-langer-wert
NEXT_PUBLIC_API_URL=http://localhost:8000
BACKEND_SECRET=gleicher-wert-wie-im-backend

# optional (Google-Login)
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
```

```bash
npm run dev
```

Öffnen: <http://localhost:3000>

## Beta-Betrieb

- `REGISTRATION_OPEN=false` – keine neuen Registrierungen, nur Warteliste.
- `BETA_APPROVAL=true` – neue Konten müssen erst freigeschaltet werden.
- Nicht beurteilbare Videos werden automatisch nicht aufs Kontingent angerechnet.

## Deployment

Push auf `main` → Vercel baut das Frontend, Railway das Backend (Dockerfile mit ffmpeg). Umgebungsvariablen werden im jeweiligen Dashboard gepflegt, nicht im Repo.
