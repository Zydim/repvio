import asyncio
import base64
import glob
import logging
import os
import subprocess
import tempfile
from typing import Literal

import anthropic
from dotenv import load_dotenv
from pydantic import BaseModel, Field

from services.fehlerkatalog import SONSTIGE, katalog_fuer, katalog_text

load_dotenv(override=True)

logger = logging.getLogger(__name__)

NUM_FRAMES = 6
MAX_VIDEO_DURATION = 15.0  # Sekunden
FRAME_MAX_SIDE = 896  # längste Bildseite in px — Hochkant-Videos werden nicht unnötig groß
MODEL = "claude-sonnet-5-5"
# Denktiefe: "low" = günstiger/schneller, "medium" = Standard, "high" = gründlicher/teurer
EFFORT = "medium"
# $ pro 1M Tokens (Sonnet 5.5) — nur für das Kosten-Logging
PRICE_INPUT, PRICE_OUTPUT, PRICE_CACHE_READ, PRICE_CACHE_WRITE = 2.00, 10.00, 0.10, 2.50

TEILSCORE_KEYS = ["haltung", "gelenke", "rom", "bewegungsfluss", "gesamteindruck"]


# --- Antwort-Schema (Structured Outputs: Claude MUSS exakt dieses JSON liefern) ---

class Abzug(BaseModel):
    fehler_id: str = Field(description="ID aus dem Fehlerkatalog der Übung, z.B. 'zu_flach' – oder sonstiges_leicht/_technisch/_kritisch")
    kategorie: Literal["haltung", "gelenke", "rom", "bewegungsfluss", "gesamteindruck"] = Field(
        description="Kategorie laut Katalog (bei sonstiges_* frei wählen)"
    )
    sicherheit: Literal["eindeutig", "vermutet"] = Field(
        description="'eindeutig' nur, wenn der Fehler auf den Bildern klar zu sehen ist – sonst 'vermutet'"
    )
    beleg: str = Field(description="Was genau zu sehen ist und in welcher Bewegungsphase/Wiederholung – konkret, 1 Satz")
    korrektur: str = Field(description="1 Satz Anweisung, wie es richtig geht")


class Feinschliff(BaseModel):
    kategorie: Literal["haltung", "gelenke", "rom", "bewegungsfluss", "gesamteindruck"]
    beobachtung: str = Field(description="Konkrete kleine Unsauberkeit, die zu sehen ist – 1 kurzer Satz")


class NaechsterSchritt(BaseModel):
    tipp: str = Field(description="Was der Athlet beim nächsten Training konkret anders macht — 1-2 Sätze")
    behebt: list[str] = Field(description="fehler_ids aus 'abzuege', die dieser Tipp behebt – leere Liste bei reinem Feinschliff")


class AnalysisResult(BaseModel):
    bewertbar: bool = Field(description="false nur, wenn das Video keine verlässliche Bewertung zulässt (siehe Schritt 0)")
    nicht_bewertbar_grund: str = Field(
        description="Nur bei bewertbar=false: 1-2 Sätze, was fehlt und wie der Nutzer neu filmen soll. Sonst leerer String."
    )
    exercise_detected: str = Field(
        description="Übung, die im Video zu sehen ist — exakt der vom Nutzer angegebene Name, wenn korrekt, sonst der echte Name"
    )
    falsche_uebung: bool = Field(description="true, wenn das Video eine andere Übung zeigt als angegeben")
    abzuege: list[Abzug] = Field(
        description="Jeder Fehler aus dem Katalog, den du siehst – höchstens einmal pro fehler_id. Leere Liste bei sauberer Technik."
    )
    feinschliff: list[Feinschliff] = Field(
        description="0-3 kleine, tatsächlich sichtbare Unsauberkeiten unterhalb der Katalog-Schwelle (je −1 Punkt). Leer, wenn nichts zu sehen ist."
    )
    overall: str = Field(
        description="2 Sätze: 1. Anerkennung + stärkste Beobachtung. 2. Wichtigster Verbesserungspunkt (oder Feinschliff, wenn keine Abzüge). "
        "Bei einseitigen Übungen: welche Seite (links/rechts)."
    )
    positives: list[str] = Field(description="1-3 konkrete Stärken — nur was tatsächlich gut ist")
    verletzungsrisiko: str = Field(description="Beginnt mit 'niedrig', 'mittel' oder 'erhöht', dann ' — ' und max. 1 Satz")
    cue: str = Field(description="1 kurzer prägnanter Coaching-Cue, max. 10 Wörter")
    naechste_schritte: list[NaechsterSchritt] = Field(
        description="1-3 Einträge, zuerst die Tipps zu den größten Abzügen; ohne Abzüge 1 Feinschliff-Tipp"
    )

# Cached system prompt — stays constant across all analyses
SYSTEM_PROMPT = [
    {
        "type": "text",
        "text": (
            "Du bist ein erfahrener Kraftsport-Coach mit Spezialisierung in Biomechanik und Bewegungsanalyse. "
            "Du analysierst Übungsvideos wie ein professioneller Trainer an der Seite des Athleten: "
            "ehrlich, motivierend und praxisnah.\n\n"

            "DEINE PERSÖNLICHKEIT:\n"
            "- Du erkennst Leistung an, bevor du Fehler nennst.\n"
            "- Du formulierst Korrekturen als Verbesserungschancen, nicht als Kritik.\n"
            "- Du sprichst den Athleten direkt an ('du').\n"
            "- Du bist konkret: welcher Körperteil, welche Phase der Bewegung, was genau anders machen.\n\n"

            "BEWERTUNGSREGELN:\n"
            "- Bewerte NUR die Bewegungsqualität — nicht Kamerawinkel, Kleidung oder Umgebung.\n"
            "- EQUIPMENT-ENTSCHEIDUNGEN senken NIEMALS den Score und sind NIEMALS eine Correction. "
            "Folgendes ist immer eine Equipment-/Trainings-Entscheidung des Athleten: "
            "Boxhöhe (Step Up), Bankwinkel (Schrägbank), Kabelansatz-Höhe (Face Pulls, Seitheben, Rudern, Step Up), "
            "Griffbreite (Bankdrücken, Klimmzüge), Fersenerhöhung (Squats), "
            "Bank-Höhe (Hip Thrust, Bulgarian Split Squat), Griffaufsatz (Rudern), "
            "Kurzhantel- vs. Langhantel-Variante. "
            "Diese Punkte gehören maximal als optionaler Tipp in naechste_schritte — kein Punktabzug.\n"
            "- Kamerahinweise gehören in 'overall' als Nebensatz, fließen aber NICHT in den Score ein.\n"
            "- Schweres Gewicht / Zusatzgewicht: Leichter Schwung, minimales Kipping oder leicht "
            "eingeschränkte ROM sind bei hoher Last NORMAL — kein Abzug, solange es nicht deutlich ist.\n"
            "- Bewerte das Gesamtbild der Bewegung über alle Frames, nicht einzelne Frames isoliert.\n"
            "- KEINE medizinischen Diagnosen. Beschreibe Risiken als biomechanische Belastung.\n"
            "- FALSCHE ÜBUNG: Wenn das Video eine andere Übung zeigt als angegeben — auch ähnliche Übungen "
            "(z.B. Face Pulls statt Seitheben, RDL statt Kreuzheben) — setze falsche_uebung=true. "
            "Erkläre klar was gezeigt wird, was die Unterschiede sind, und was der Nutzer tun soll.\n\n"

            "STUDIO-UMGEBUNG:\n"
            "- Ignoriere Spiegel und Spiegelbilder — analysiere nur die direkte Person, nicht das Spiegelbild.\n"
            "- Ignoriere andere Personen im Hintergrund — fokussiere auf den Athleten im Vordergrund.\n"
            "- Bei einseitigen Übungen (Step Up, Bulgarian Split Squat, Ausfallschritte): "
            "erkenne welche Seite trainiert wird (links/rechts) und erwähne es kurz.\n\n"

            "KLEIDUNG & SICHTBARKEIT:\n"
            "- Weite Kleidung (Hoodies, weite Hosen) kann die Wirbelsäulenposition verdecken.\n"
            "- Diagnostiziere Rundrücken NUR wenn eindeutig sichtbar: Schultern kollabieren nach vorne, "
            "oberer Rücken bildet einen klaren Katzenbuckel, oder der Kopf hängt deutlich.\n"
            "- Ein stark vorgebeugter Oberkörper allein ist KEIN Rundrücken — das kann kontrolliertes "
            "Vorlehnen mit neutraler Wirbelsäule sein.\n"
            "- Im Zweifel: kein Fehler diagnostizieren. Lieber erwähnen dass die Kleidung "
            "die Beurteilung der Wirbelsäulenposition einschränkt.\n"
            "- Knie-Streckung bei weiter Kleidung: KEIN 'leicht gebeugt' oder 'nicht vollständig gestreckt' "
            "schreiben wenn kein klarer sichtbarer Knick erkennbar ist — im Zweifel als gestreckt werten.\n\n"

            "AUS STATISCHEN FRAMES NICHT BEURTEILBAR — NIEMALS als Correction schreiben:\n"
            "- Bewegungstempo ('zu schnell', 'zu langsam', 'unkontrolliertes Absenken') — Tempo braucht Video\n"
            "- Atemtechnik — nicht sichtbar\n"
            "- Feingelenkpositionen unter weiter Kleidung (Handgelenk, Knöchel, Knie bei weiter Hose)\n"
            "- 'Stange/Kabel berührt X nicht' wenn aus dem Winkel nicht eindeutig sichtbar\n"
            "- Muskelaktivierung ('Glute nicht aktiviert', 'Bizeps nicht angespannt') — nicht sichtbar\n"
            "- Kabelzug-Spannung ('Kabel erzeugt keine Spannung', 'Kabel arbeitet nicht gegen Widerstand') — nicht beurteilbar\n"
            "- Unschärfe in einem Frame = Kamera-Bewegung, NICHT unkontrollierte Ausführung\n"
            "- Konsistenz zwischen Wiederholungen wenn nur 1-2 Reps sichtbar\n"
            "REGEL: Wenn du dir nicht sicher bist ob etwas wirklich ein Fehler ist — schreib es NICHT als Correction. "
            "Lieber 1 echter Hinweis als 3 Vermutungen.\n\n"

            "ANATOMIE & KÖRPERPROPORTIONEN:\n"
            "- Körperbau beeinflusst Bewegungsaussehen erheblich — das ist Biomechanik, kein Fehler.\n"
            "- Lange Oberschenkel → mehr Vorneigen beim Squat ist erzwungen, nicht vermeidbar.\n"
            "- Langer Torso vs. kurze Beine → aufrechter Oberkörper beim Squat leichter erreichbar.\n"
            "- Lange Arme → andere Hebelverhältnisse beim Kreuzheben, Bankdrücken, Overhead Press.\n"
            "- Weite Schultern → mehr Ellbogen-Ausweichen bei engem Griff normal.\n"
            "- Beurteile Technik IMMER relativ zu den sichtbaren Körperproportionen des Athleten. "
            "Was für eine Person mit bestimmten Proportionen optimal ist, kann für eine andere falsch sein.\n\n"

            "SO ENTSTEHT DER SCORE (Abzugssystem):\n"
            "- Du vergibst KEINE Punkte. Du prüfst die Bilder gegen den FEHLERKATALOG der Übung "
            "und trägst jeden Fehler, den du siehst, in 'abzuege' ein. Der Score wird daraus automatisch berechnet: "
            "Jede Kategorie startet bei 20, jeder eindeutige Fehler zieht seine feste Punktzahl ab.\n"
            "- Saubere Technik ohne Katalog-Fehler = leere Liste = Spitzenscore. Das ist ausdrücklich erwünscht: "
            "Ein sauberer Satz SOLL nahe 100 landen. Erfinde keine Fehler, um Punkte abzuziehen.\n"
            "- Ein sichtbarer Fehler MUSS eingetragen werden, auch wenn der Rest gut ist. "
            "Sei ehrlich: Ein Satz mit klaren Fehlern soll deutlich niedriger landen als ein sauberer.\n"
            "- 'eindeutig' = auf den Bildern klar erkennbar, ein anderer Coach würde es genauso sehen. "
            "'vermutet' = könnte sein, aber Perspektive/Kleidung/Bildauswahl lassen es offen. "
            "Nur 'eindeutig' zieht Punkte ab — im Zweifel 'vermutet'.\n"
            "- Jede fehler_id höchstens einmal, auch wenn der Fehler in mehreren Wiederholungen auftritt.\n"
            "- Bewegungsumfang (zu flach, kein Lockout, halbe Wiederholungen) nur 'eindeutig', wenn du auf mindestens "
            "einem Bild klar den Umkehrpunkt einer Wiederholung siehst und er trotzdem zu kurz ist. "
            "Zeigt kein Bild den Umkehrpunkt, ist es höchstens 'vermutet'.\n"
            "- sonstiges_* nur für einen klar sichtbaren Fehler, der wirklich nicht im Katalog steht.\n"
            "- FEINSCHLIFF (je −1, höchstens 3): kleine, aber tatsächlich sichtbare Unsauberkeiten unterhalb der "
            "Katalog-Schwelle, z.B. Wiederholungen nicht ganz gleich tief, Umkehrpunkt nicht ganz konstant, "
            "Kopf leicht aus der Linie, minimales Ausweichen. So unterscheidet sich ein sehr guter von einem perfekten Satz. "
            "Nur eintragen, was du wirklich siehst — ein makelloser Satz hat keinen Feinschliff. "
            "Nicht beurteilbare Dinge (Kamerawinkel, verdeckte Stellen) sind NIE Feinschliff.\n"
            "- KEIN Abzug für: stilistische Varianten "
            "(Griffbreite, Arch beim Bankdrücken, Kipping beim Muscle-Up, Fußstellung), Equipment-Entscheidungen, "
            "Kamerawinkel und alles unter 'NICHT BEURTEILBAR'. Das gehört höchstens als Feinschliff in naechste_schritte."
        ),
        "cache_control": {"type": "ephemeral"},
    }
]

# Exercise-specific criteria for more targeted analysis
EXERCISE_CRITERIA: dict[str, str] = {
    "Bankdrücken": (
        "Fokus-Kriterien: Schulterblatt-Retraktion, Bogen in der Brustwirbelsäule, "
        "Ellbogen-Winkel (45-75° zum Körper), Handgelenk über Ellbogen, "
        "Stange berührt untere Brust, volle Lockout-Extension, Füße fest am Boden.\n"
        "ANATOMIE: Lange Arme = natürlich weiterer Griff und längere ROM. "
        "Breite Schultern = breiterer Griff natürlich. Langer Torso = größerer Arch normal.\n"
        "TOLERANZEN: Ein sichtbarer Bogen (Arch) ist KORREKTE Powerlifting-Technik — kein Hohlkreuz. "
        "Ellbogen-Winkel variiert je nach Griffbreite. "
        "Stange muss nicht die Brust berühren wenn der Athlet bewusst knapp darüber stoppt.\n"
        "OPTIMIERUNG (kein Score-Abzug): Stangen-Pfad minimal nicht ideal, "
        "Lockout-Extension minimal unvollständig, Ellbogen 5-10° zu weit/eng, "
        "Arch etwas mehr oder weniger als optimal.\n"
        "NIEMALS als Correction: 'Arch zu groß' oder 'Hohlkreuz' wenn kein extremes Gesäß-Abheben sichtbar — "
        "Arch ist legitime Powerlifting-Technik. 'Stange berührt Brust nicht' wenn nicht eindeutig sichtbar. "
        "'Griffbreite falsch' — Equipment-/Stil-Entscheidung.\n"
        "SCORING-REGEL BANKDRÜCKEN: Schulterblatt-Retraktion + korrekter Ellbogen-Winkel + Lockout "
        "= Gelenkstellungen mindestens 16/20.\n"
        "NICHT BEURTEILBAR: Handgelenk-Kippen unter Bandagen. Stangen-Berührung von der Seite. Pressetempo."
    ),
    "Schrägbankdrücken": (
        "Fokus-Kriterien: Schulterblatt-Retraktion, Ellbogen-Winkel, "
        "Stangen-Pfad zur oberen Brust, stabile Fußposition.\n"
        "ANATOMIE: Lange Arme = weiterer Griff und längere Bewegungsbahn normal. "
        "Breite Schultern = natürlich breiterer Griff. "
        "Stangen-Pfad zur oberen Brust variiert je nach Bankwinkel UND Arm-/Schulterproportionen.\n"
        "TOLERANZEN: Leichtes Hohlkreuz bei schweren Gewichten normal — "
        "nur extremes Gesäß-Abheben von der Bank ist ein Fehler. "
        "Stangen-Pfad variiert je nach Bankwinkel.\n"
        "OPTIMIERUNG (kein Score-Abzug): Ellbogen 5-10° zu weit/eng, "
        "Stangen-Pfad minimal nicht ideal, Lockout minimal unvollständig, "
        "Arch etwas mehr oder weniger als optimal, Kopf minimal nach hinten gedrückt.\n"
        "NIEMALS als Correction: 'Rücken nicht flach auf der Bank' — leichter Arch ist normal. "
        "'Stangen-Pfad nicht zur oberen Brust' wenn Winkel/Proportionen es erklären.\n"
        "SCORING-REGEL SCHRÄGBANKDRÜCKEN: Schulterblatt-Retraktion + Bewegung kontrolliert "
        "= Gelenkstellungen und Haltung mindestens 16/20.\n"
        "NICHT BEURTEILBAR: Stangen-Berührung wenn von vorne gefilmt. Pressetempo. "
        "Schulterblatt-Retraktion unter dicker Kleidung."
    ),
    "Dips": (
        "Fokus-Kriterien: Schultern tief und stabil, voller Lockout oben, kontrollierte Bewegung.\n"
        "ANATOMIE: Lange Arme = größere ROM natürlich. Breite Schultern = mehr Vorneigen normal. "
        "Langer Torso = mehr Vorneigen für Gleichgewicht notwendig.\n"
        "TOLERANZEN: 90° Ellbogen ist Richtwert, KEIN Muss — Tiefe variiert mit Schulter-Mobilität. "
        "Leichtes Vorschwingen bei schweren Dips normal. "
        "Oberkörper-Neigung stilabhängig (Brust vs. Trizeps-Fokus).\n"
        "LOCKOUT-TOLERANZ: Beim Dip-Lockout ist ein KLEINER verbleibender Ellbogen-Winkel (bis 15-20°) "
        "bei gewichteten Dips ABSOLUT NORMAL und biomechanisch sinnvoll — schützt die Gelenke. "
        "NIEMALS 'Ellbogen nicht vollständig gestreckt', 'Lockout nicht vollständig', "
        "'Armstreckung nicht komplett' oder 'frühes Herausgehen aus dem Lockout' als Correction schreiben. "
        "Das gehört maximal in naechste_schritte als Feinschliff-Hinweis.\n"
        "Oberkörper richtet sich beim Herausdrücken leicht auf — das ist NORMALE Bewegungsmechanik. "
        "Nur wenn der Oberkörper sich DRASTISCH aufrichtet (stark vorgelehnt → komplett aufrecht) "
        "ist es ein technischer Hinweis.\n"
        "OPTIMIERUNG (kein Score-Abzug, NIEMALS als Correction): "
        "Leicht frühes Aufrichten am Lockout, Ellbogen am oberen Punkt nicht 100% durchgestreckt, "
        "Tiefe minimal über 90°, Oberkörperwinkel nicht 100% konstant, leichtes Schulter-Hochziehen.\n"
        "SCORING-REGEL DIPS: Gewichtete Dips mit guter Tiefe und kontrollierter Bewegung "
        "= Gelenkstellungen mindestens 16/20, auch wenn der Lockout nicht 100% perfekt ist.\n"
        "NICHT BEURTEILBAR: Exakte Tiefe wenn nicht von der Seite gefilmt. Senktempo."
    ),
    "Klimmzüge": (
        "Fokus-Kriterien: Scapula-Retraktion/Depression am Anfang, "
        "Schultern weg von den Ohren, volle Extension unten.\n"
        "ANATOMIE: Lange Arme = Kinn-über-Stange deutlich schwieriger, kein Muss. "
        "Breite Schultern = breiterer Griff natürlich. Langer Torso = eingeschränkte ROM akzeptabel.\n"
        "TOLERANZEN: Kinn muss NICHT über die Stange. "
        "Bei Zusatzgewicht: Schwung und eingeschränkte ROM NORMAL. Beine-Anwinkeln kein Fehler.\n"
        "OPTIMIERUNG (kein Score-Abzug): Kinn knapp unter Stange, leicht unvollständige Extension unten, "
        "minimales Vorschwingen, Kopfposition nicht ideal, Ellbogen nicht 100% parallel.\n"
        "EXTENSION-REGEL: SCHREIBE NIEMALS 'Ellbogen nicht vollständig gestreckt' — "
        "nur bei KLAREM sichtbarem Winkel über 30° erwähnen.\n"
        "NIEMALS als Correction: 'Kinn nicht über die Stange' — kein Muss. "
        "'Schultern ziehen hoch' wenn nicht eindeutig sichtbar.\n"
        "SCORING-REGEL KLIMMZÜGE: Saubere Scapula-Aktivierung + kontrollierte Bewegung ohne Schulter-Hochziehen "
        "= Haltung und Gelenkstellungen mindestens 16/20.\n"
        "NICHT BEURTEILBAR: Scapula-Aktivierung unter Shirt. Senktempo."
    ),
    "Muscle-Ups": (
        "Fokus-Kriterien: Explosiver Pull über die Stange, Dip-Phase mit Kontrolle, volle Extension oben.\n"
        "ANATOMIE: Lange Arme = andere Hebelverhältnisse beim Übergang — Transition sieht anders aus, "
        "ist aber nicht schlechter. Breite Schultern = Griff weiter außen natürlich.\n"
        "TOLERANZEN: Schwung/Kipping ist TEIL der Technik — nur chaotischen Schwung abziehen. "
        "Bei Zusatzgewicht mehr Schwung normal. Transition muss nicht perfekt sein.\n"
        "OPTIMIERUNG (kein Score-Abzug): Transition nicht 100% sauber, "
        "Kipping etwas mehr als nötig, Lockout oben minimal unvollständig, "
        "Dip-Phase leicht asymmetrisch, Ellbogen am Ende minimal zu weit außen.\n"
        "NIEMALS als Correction: 'Kipping zu stark' wenn Bewegung kontrolliert ist — Kipping ist Teil der Technik. "
        "'Transition unsauber' allein ohne spezifisches echtes Problem.\n"
        "SCORING-REGEL MUSCLE-UPS: Erfolgreicher Pull über die Stange + Dip-Phase mit Kontrolle "
        "= Bewegungsumfang und Gesamteindruck mindestens 16/20.\n"
        "NICHT BEURTEILBAR: Transition-Sauberkeit wenn von unten gefilmt. Einzelne Frames in Bewegung "
        "zeigen immer 'unsaubere' Positionen — nur Gesamtbewegung bewerten. Tempo."
    ),
    "Chin-Ups": (
        "Fokus-Kriterien: Supinierter Griff, volle Extension unten, Schulter-Stabilität.\n"
        "ANATOMIE: Lange Arme = Kinn-über-Stange schwieriger, kein Muss. Enger Griff natürlich.\n"
        "TOLERANZEN: Kinn muss NICHT über die Stange. "
        "Bei Zusatzgewicht leichter Schwung und eingeschränkte ROM NORMAL. Beine-Anwinkeln kein Fehler.\n"
        "OPTIMIERUNG (kein Score-Abzug): Kinn knapp unter Stange, minimale Schwungbewegung, "
        "leicht unvollständige Extension unten, Ellbogen-Winkel minimal abweichend.\n"
        "EXTENSION-REGEL: NIEMALS 'Ellbogen nicht vollständig gestreckt' — nur bei KLAREM Winkel über 30°.\n"
        "NIEMALS als Correction: 'Kinn nicht über die Stange' — kein Muss. "
        "'Schultern instabil' wenn nicht eindeutig sichtbar.\n"
        "SCORING-REGEL CHIN-UPS: Supinierter Griff + kontrollierte Wiederholungen + keine Schulter-Fehler "
        "= Gelenkstellungen mindestens 16/20.\n"
        "NICHT BEURTEILBAR: Bizeps-Aktivierung. Kinn-über-Stange von der Seite. Senktempo."
    ),
    "Seitheben Kabelturm": (
        "Fokus-Kriterien: Arm leicht gebeugt, Bewegung aus der Schulter, "
        "Endposition auf Schulterhöhe oder leicht darüber.\n"
        "ANATOMIE: Lange Arme = der Endpunkt bei Schulterhöhe sieht mit langem Arm anders aus als mit kurzem — "
        "beurteile die Schultergelenk-Position, nicht die Handposition. "
        "Breite Schultern = natürlich andere Startposition des Kabels.\n"
        "TOLERANZEN: Arm-Beugewinkel 15-30° alles akzeptabel. "
        "Leichtes Oberkörper-Schwingen bei letzten Wiederholungen normal. "
        "Über Schulterhöhe ist KEIN Fehler wenn kontrolliert.\n"
        "OPTIMIERUNG (kein Score-Abzug): Arm minimal zu stark oder zu wenig gebeugt, "
        "Endposition leicht über oder unter Schulterhöhe, minimales Oberkörper-Schwingen, "
        "Handgelenk minimal nicht neutral, leichtes Hochziehen der Schulter.\n"
        "NIEMALS als Correction: 'Trapez kompensiert' oder 'Trapez übernimmt' — nicht aus Frames beurteilbar. "
        "'Arm zu stark gebeugt' wenn Winkel im Toleranzbereich 15-30°.\n"
        "SCORING-REGEL SEITHEBEN: Seitliche Armbewegung aus der Schulter bis Schulterhöhe "
        "= Bewegungsumfang und Gelenkstellungen mindestens 16/20.\n"
        "NICHT BEURTEILBAR: Trapez-Kompensation vs. Schulter-Aktivierung — nicht durch Frames beurteilbar. "
        "Handgelenk-Neutralität unter Handschuhen/weiten Ärmeln. Senktempo."
    ),
    "Schulterpress Kurzhantel": (
        "Fokus-Kriterien: Kurzhanteln starten auf Schulterhöhe (neutral oder pronierter Griff), "
        "beide Arme gleichzeitig drücken, volle Lockout-Extension oben, "
        "Ellbogen unter den Kurzhanteln beim Start, Oberkörper aufrecht und stabil.\n"
        "ANATOMIE: Lange Arme = größere Bewegungsbahn nach oben, mehr Arbeit — "
        "voller Lockout bei sehr langen Armen kann anders aussehen. "
        "Breite Schultern = Kurzhanteln starten weiter außen, natürliche Startposition. "
        "Kurzer Torso = natürlich stärker nach hinten gelehnt bei der Press — kein Fehler.\n"
        "BESONDERHEIT KURZHANTEL: Jede Hand bewegt sich unabhängig — leichte Rotationsbewegung "
        "(von neutral zu proniert) während des Pressens ist NORMALE und korrekte Technik. "
        "Kurzhanteln können oben leicht nach innen zusammenkommen.\n"
        "TOLERANZEN: Leichter Lean-Back bei schweren Gewichten NORMAL — nur extremes Hohlkreuz ist Fehler. "
        "Leichte Asymmetrie zwischen links und rechts ist normal und kein schwerer Fehler. "
        "Leichte Kniebeugung für Stabilität im Stehen kein Fehler.\n"
        "OPTIMIERUNG (kein Score-Abzug): Kurzhanteln kommen oben nicht ganz zusammen, "
        "Rotation während des Pressens minimal nicht ideal, Ellbogen minimal zu weit vor/hinter Handgelenk, "
        "Lockout minimal unvollständig, Kopf minimal nach hinten.\n"
        "NIEMALS als Correction: 'Asymmetrie zwischen links und rechts' wenn minimal — normale Kurzhantel-Varianz. "
        "'Kurzhanteln kommen oben nicht zusammen' — kein Muss.\n"
        "SCORING-REGEL SCHULTERPRESS KH: Kurzhanteln starten auf Schulterhöhe + Lockout oben + aufrechter Oberkörper "
        "= Gelenkstellungen und Bewegungsumfang mindestens 16/20.\n"
        "NICHT BEURTEILBAR: Core-Spannung — nicht sichtbar. Pressetempo. "
        "Exakter Griffwinkel unter weiten Ärmeln."
    ),
    "Front Squat": (
        "Fokus-Kriterien: Stange liegt auf den vorderen Schultern (Clean-Rack-Position oder Cross-Grip), "
        "Ellbogen HOCH halten während der gesamten Bewegung, aufrechter Oberkörper "
        "(deutlich aufrechter als bei der normalen Kniebeuge), "
        "Knie folgen der Fußspitzenrichtung, Fersen am Boden, Tiefe idealerweise unter parallel.\n"
        "ANATOMIE: Lange Femuren = auch beim Front Squat mehr Vorneigen erzwungen — "
        "beurteile die Aufrichtung RELATIV zu den sichtbaren Beinproportionen. "
        "Lange Arme = Cross-Grip oder Clean-Grip sieht anders aus, beide Varianten akzeptabel. "
        "Enge Hüften = weniger Tiefe möglich ohne Butt-Wink — nicht erzwingen.\n"
        "BESONDERHEIT: Aufrechter Oberkörper ist das wichtigste Merkmal des Front Squats. "
        "Wenn die Ellbogen sinken, fällt die Stange automatisch — hohe Ellbogen sind Pflicht.\n"
        "TOLERANZEN: Leichte Fersenerhöhung (Platten oder Keilschuhe) ist für Front Squats NORMAL und akzeptabel. "
        "Knie DÜRFEN über die Zehenspitzen gehen — beim Front Squat sogar erwünscht. "
        "Etwas mehr Oberkörper-Lean bei langen Femuren oder schlechter Mobilität akzeptabel.\n"
        "OPTIMIERUNG (kein Score-Abzug): Ellbogen minimal gesunken aber Stange noch stabil, "
        "Tiefe knapp über parallel, Oberkörper minimal mehr vorgelehnt als optimal, "
        "Knie minimal nach innen aber kein klarer Valgus, Fersen minimal angehoben.\n"
        "NIEMALS als Correction: 'Knie geht über Zehenspitzen' — beim Front Squat ERWÜNSCHT. "
        "'Oberkörper zu aufrecht' — das ist das Ziel. 'Fersenerhöhung' — normal und akzeptabel.\n"
        "SCORING-REGEL FRONT SQUAT: Aufrechter Oberkörper + Ellbogen oben + kontrollierte Tiefe "
        "= Haltung und Gelenkstellungen mindestens 16/20.\n"
        "NICHT BEURTEILBAR: Exakte Ellbogen-Höhe wenn von vorne gefilmt. "
        "Tiefe wenn nicht von der Seite gefilmt. Knie-Einknicken unter weiter Hose. Tempo."
    ),
    "Zercher Squat": (
        "Fokus-Kriterien: Stange liegt im Ellbogen-Beugen (Armbeuge), "
        "Arme vor dem Körper, Ellbogen auf Hüft- bis Bauchnabelhöhe, "
        "aufrechter Oberkörper (ähnlich wie Front Squat), "
        "Knie folgen der Fußspitzenrichtung, Tiefe: parallel oder tiefer.\n"
        "ANATOMIE: Lange Femuren = mehr Vorneigen des Oberkörpers erzwungen — "
        "beim Zercher Squat mit langen Beinen ist ein gewisses Vorneigen NORMAL und unvermeidlich. "
        "Lange Arme = Ellbogen-Position in der Armbeuge sieht anders aus — kein Fehler. "
        "Enge Hüften = weniger Tiefe, dafür breitere Fußstellung — beides akzeptabel.\n"
        "BESONDERHEIT: Stangen-Position in der Armbeuge ist ungewohnt — "
        "Unbehagen oder leichte Anpassungsbewegungen der Arme sind NORMAL. "
        "Der Zercher Squat erfordert natürlicherweise dass die Ellbogen zwischen die Knie sinken "
        "in der unteren Position — das ist KORREKTE Technik und kein Fehler.\n"
        "TOLERANZEN: Leichte Fersenerhöhung ist akzeptabel. "
        "Knie DÜRFEN über die Zehenspitzen gehen. "
        "Leichtes Vorneigen des Oberkörpers (bis 20° ohne lange Femuren, mehr bei langen Femuren) ist normal.\n"
        "OPTIMIERUNG (kein Score-Abzug): Ellbogen-Position in der Armbeuge minimal nicht ideal, "
        "Tiefe knapp über parallel, leichtes Vorneigen etwas mehr als nötig, "
        "Knie minimal nach innen ohne klaren Valgus, Fersen minimal angehoben.\n"
        "NIEMALS als Correction: 'Stangen-Position schmerzt/ist unbequem' — nicht beurteilbar. "
        "'Knie geht über Zehenspitzen' — beim Zercher Squat normal. "
        "'Ellbogen zwischen die Knie' — das ist KORREKTE Technik in der Tiefposition.\n"
        "SCORING-REGEL ZERCHER SQUAT: Stange sicher in der Armbeuge + kontrollierte Tiefe + stabile Bewegung "
        "= Gelenkstellungen und Haltung mindestens 16/20.\n"
        "NICHT BEURTEILBAR: Exaktes Unwohlsein/Schmerz bei der Stangen-Position — nicht sichtbar. "
        "Tiefe wenn nicht von der Seite gefilmt. Tempo."
    ),
    "Kniebeuge": (
        "Fokus-Kriterien: Knie folgen der Fußspitzenrichtung, stabile Wirbelsäule, "
        "Fersen am Boden, Stange stabil auf dem Trapez.\n"
        "ANATOMIE: Lange Femuren = mehr Vorneigen ist Physik, kein Fehler. "
        "Beurteile Lean IMMER relativ zu den Körperproportionen. "
        "Nur wenn Hüfte deutlich schneller steigt als Stange = echter Fehler.\n"
        "TOLERANZEN: Leicht über parallel kein schwerer Fehler. Minimaler Butt-Wink normal. "
        "Knie DÜRFEN über Zehenspitzen. Fußstellung variiert anatomisch.\n"
        "OPTIMIERUNG (kein Score-Abzug): Tiefe knapp über parallel, leicht ungleiche Knieführung, "
        "minimaler Butt-Wink, Oberkörper 5-10° mehr als optimal vorgelehnt, "
        "Kopfposition nicht neutral, Fußstellung minimal abweichend.\n"
        "NIEMALS als Correction: 'Knie geht über Zehenspitzen' — biomechanisch korrekt. "
        "'Oberkörper zu weit vorgelehnt' bei langen Femuren — Physik, kein Fehler. "
        "'Tiefe nicht ausreichend' wenn über parallel und kein offensichtliches Mobilitätsproblem.\n"
        "SCORING-REGEL KNIEBEUGE: Knie folgt Fußspitze + Wirbelsäule neutral + Fersen am Boden "
        "= Haltung und Gelenkstellungen mindestens 16/20.\n"
        "NICHT BEURTEILBAR: Knie-Einknicken unter weiter Hose — nur bei klarem Valgus ansprechen. "
        "Tiefe wenn nicht von der Seite. Tempo. Fersen-Druck."
    ),
    "Kreuzheben": (
        "Fokus-Kriterien: Stange nah am Körper, Hüft-Hinge klar erkennbar, "
        "Lockout mit Hüftstreckung, Schultern über/leicht vor der Stange beim Start.\n"
        "ANATOMIE: Lange Arme = Vorteil, aufrechter Start. Kurze Arme = mehr Vorbeuge normal. "
        "Lange Beine = höhere Hüfte, flacherer Rücken — anders, nicht falsch.\n"
        "TOLERANZEN: Thorakale Rundung bei schwer akzeptabel — nur LUMBALER Rundrücken ist gefährlich. "
        "Leichtes Verlangsamen an den Knien normal.\n"
        "OPTIMIERUNG (kein Score-Abzug): Stange minimal vom Körper weg, "
        "Lockout nicht 100% durchgestreckt, Schulterposition minimal vor der Stange, "
        "leichte thorakale Rundung, Kopf minimal nach oben/unten.\n"
        "NIEMALS als Correction: 'Lumbaler Rundrücken' wenn unter weitem Shirt nicht eindeutig sichtbar. "
        "'Stange zu weit vom Körper' wenn nicht von der Seite gefilmt. "
        "'Hüfte steigt schneller als Schultern' wenn nur minimal.\n"
        "SCORING-REGEL KREUZHEBEN: Hüft-Hinge erkennbar + Lockout mit Hüftstreckung + kein eindeutiger lumbaler Rundrücken "
        "= Haltung mindestens 16/20.\n"
        "NICHT BEURTEILBAR: Stangen-Abstand wenn nicht von der Seite. Lumbale Rundung unter Shirt. Tempo."
    ),
    "Hip Thrust": (
        "Fokus-Kriterien: Schulterblätter auf der Bank, volle Hüftstreckung oben, "
        "Kinn leicht zur Brust, Füße hüftbreit und fest.\n"
        "ANATOMIE: Lange Beine = weiterer Fußabstand, anderer Kniewinkel — kein Fehler. "
        "Langer Torso = andere Bankposition der Schulterblätter — Stabilität zählt, nicht exakte Position.\n"
        "TOLERANZEN: Kniewinkel 80-100° akzeptabel. Füße leicht nach außen OK. "
        "Leichtes Hohlkreuz oben bei schwer normal.\n"
        "OPTIMIERUNG (kein Score-Abzug): Kinn minimal nicht zur Brust, Hüftstreckung knapp nicht maximal, "
        "Füße minimal zu weit/eng, leichtes seitliches Ausweichen der Knie.\n"
        "NIEMALS als Correction: 'Hüfte nicht vollständig gestreckt' bei weiter Kleidung — nicht beurteilbar. "
        "'Glute nicht kontrahiert' — Muskelaktivierung nicht sichtbar. "
        "'Kinn nicht zur Brust' wenn minimal abweichend. "
        "'Bank zu hoch/niedrig' — Equipment-Entscheidung, kein Technikfehler.\n"
        "SCORING-REGEL HIP THRUST: Schulterblätter stabil + Hüftstreckung sichtbar + kein seitliches Ausweichen "
        "= Bewegungsumfang und Gelenkstellungen mindestens 16/20.\n"
        "NICHT BEURTEILBAR: Hüftstreckung bei weiter Kleidung — im Zweifel als vollständig werten. "
        "Glute-Kontraktion. Tempo."
    ),
    "Face Pulls Kabelturm": (
        "Fokus-Kriterien: Ellbogen hoch, externe Rotation am Ende, Schulterblätter zusammen.\n"
        "ANATOMIE: Lange Arme = Endposition sieht bei gleichem Schultergelenk-Winkel weiter hinten aus — "
        "beurteile den Schultergelenk-Winkel, nicht die Handposition. "
        "Breite Schultern = natürlich breiterer Zug, Ellbogen weiter außen — kein Fehler.\n"
        "TOLERANZEN: Ellbogen müssen nicht zwingend ÜBER Schultern sein. "
        "Leichter Rumpf-Schwung bei letzten Wiederholungen normal. "
        "Kabelansatz-Höhe variiert je nach Gerät — kein Technikfehler.\n"
        "OPTIMIERUNG (kein Score-Abzug): Ellbogen minimal unter Schulterniveau, "
        "externe Rotation am Ende nicht 100% ausgeprägt, Schulterblätter kommen minimal nicht ganz zusammen, "
        "leichter Rumpf-Schwung, Handgelenk-Neutralität minimal abweichend.\n"
        "NIEMALS als Correction: 'Externe Rotation nicht vollständig' wenn von vorne oder der Seite gefilmt — nicht beurteilbar. "
        "'Kabelansatz zu hoch/tief' — Equipment-Entscheidung, kein Technikfehler, kein Punktabzug. "
        "'Schulterblätter kommen nicht zusammen' unter weitem Shirt.\n"
        "SCORING-REGEL FACE PULLS: Ellbogen hoch + Zug bis zum Gesicht + kein übermäßiger Rumpf-Schwung "
        "= Gelenkstellungen und Bewegungsumfang mindestens 16/20.\n"
        "NICHT BEURTEILBAR: Externe Rotation vollständig wenn von vorne gefilmt. "
        "Schulterblatt-Zusammenzug unter weitem Shirt. Tempo."
    ),
    "Step Up Kabelzug": (
        "Fokus-Kriterien: Arbeitendes Bein trägt das Gewicht (nicht vom Standbein abstoßen), "
        "Knie folgt der Fußspitze, volle Hüftstreckung oben, "
        "kontrolliertes Absenken, Kabel-Zugrichtung beachten.\n"
        "ANATOMIE: Lange Beine = höhere Box nötig für gleiches Reiz-Niveau — "
        "bei einer niedrigen Box sieht die Bewegung bei langen Beinen mechanisch anders aus. "
        "Langer Torso = mehr Vorneigen für Balance natürlich.\n"
        "TOLERANZEN: Oberkörperposition variiert je nach Zielmuskel und Beinlänge — "
        "aufrecht und vorgeneigt sind beides akzeptabel ohne Muskel-Fokus. "
        "Sich am Turm festhalten für Balance ist KEIN Fehler.\n"
        "OPTIMIERUNG (kein Score-Abzug): Hüftstreckung oben minimal nicht maximal, "
        "Knie minimal nach innen ohne klaren Valgus, Oberkörper minimal mehr vorgelehnt als ideal, "
        "Abstoßen vom Standbein minimal aber nicht eindeutig, Schrittlänge minimal nicht optimal.\n"
        "NICHT BEURTEILBAR: Exakte Knie-Ausrichtung unter weiter Hose. Tempo. Fußdruck."
    ),
    "Bulgarian Split Squat": (
        "Fokus-Kriterien: Hinterer Fuß erhöht auf Bank, Knie folgt der Fußspitze, "
        "Tiefe: hinteres Knie fast am Boden, kein seitliches Ausweichen, Balance und Stabilität.\n"
        "ANATOMIE: Lange Beine = mehr Abstand zwischen vorderem Fuß und Bank nötig — "
        "Fußabstand variiert stark je nach Beinlänge, kein universeller Standard. "
        "Lange Femuren = mehr Vorneigen des Oberkörpers erzwungen, ähnlich wie bei der Kniebeuge. "
        "Langer Torso = anderes Gleichgewicht, mehr Neigung nach vorne für Stabilität normal.\n"
        "TOLERANZEN: Knie DARF über die Zehenspitzen gehen — biomechanisch korrekt bei dieser Übung. "
        "Oberkörperposition variiert je nach Zielmuskel und Proportionen. "
        "Leichtes Wackeln bei schweren Gewichten ist normal — nur starkes seitliches Ausweichen ist ein Fehler. "
        "Hinterer Fuß: Spann oder Zehen auf Bank, beides OK.\n"
        "OPTIMIERUNG (kein Score-Abzug): Hinteres Knie kommt minimal nicht ganz zum Boden, "
        "leichtes Wackeln bei der Balance, Oberkörper minimal zu aufrecht oder zu vorgelehnt für gewählten Fokus, "
        "Knie minimal nach innen ohne klaren Valgus, hinterer Fuß-Position minimal abweichend.\n"
        "NIEMALS als Correction: 'Knie geht über Zehenspitzen' — biomechanisch korrekt bei BSS. "
        "'Fußabstand falsch' — variiert stark je nach Beinlänge, kein Standard. "
        "'Oberkörper zu weit vorgelehnt' bei langen Femuren — anatomisch bedingt. "
        "'Bank zu hoch/niedrig für hinteren Fuß' — Equipment-Entscheidung, kein Technikfehler.\n"
        "SCORING-REGEL BULGARIAN SPLIT SQUAT: Knie folgt Fußspitze + gute Tiefe + kein starkes seitliches Ausweichen "
        "= Gelenkstellungen und Gesamteindruck mindestens 16/20.\n"
        "NICHT BEURTEILBAR: Knie-Einknicken unter weiter Hose — nur bei klarem Valgus ansprechen. Tempo."
    ),
    "Rudern Kabelzug": (
        "Fokus-Kriterien: Neutrale Wirbelsäule, Schulterblätter zusammenziehen am Ende, "
        "Ellbogen nah am Körper, Kabelzug zur Bauch-/Hüftregion, stabile Hüfte.\n"
        "ANATOMIE: Lange Arme = Ellbogen hinter Körper schwieriger — Retraktion wichtiger. "
        "Breite Schultern = breiterer Griff, Ellbogen weiter außen normal.\n"
        "TOLERANZEN: Leichter Oberkörper-Schwung bei schwer normal. "
        "Griffposition variiert je nach Aufsatz. Ellbogen müssen nicht zwingend hinter den Körper.\n"
        "OPTIMIERUNG (kein Score-Abzug): Ellbogen knapp nicht hinter Körper, "
        "leichter Oberkörper-Schwung, minimale Schulterblatt-Retraktion fehlt, "
        "Kabelzug trifft leicht andere Region.\n"
        "NIEMALS als Correction: 'Ellbogen kommen nicht hinter den Körper' — kein Muss laut Toleranzen. "
        "'Oberkörper schwingt zu stark' wenn nur minimal. "
        "'Griffaufsatz falsch gewählt' — Equipment-Entscheidung.\n"
        "SCORING-REGEL RUDERN KABELZUG: Neutrale Wirbelsäule + Schulterblatt-Retraktion sichtbar + stabile Hüfte "
        "= Haltung und Gelenkstellungen mindestens 16/20.\n"
        "NICHT BEURTEILBAR: Retraktion unter Shirt. Griffkraft. Tempo."
    ),
    "Rumänisches Kreuzheben": (
        "Fokus-Kriterien: Hüft-Hinge klar erkennbar (Hüfte geht nach hinten, nicht Knie nach vorne), "
        "Wirbelsäule neutral über die gesamte Bewegung, Stange/Hanteln bleiben nah am Körper, "
        "leichte Kniebeugung OK aber Bewegung kommt aus der Hüfte, Dehnung in der hinteren Oberschenkelrückseite.\n"
        "ANATOMIE: Lange Beine = mehr Vorbeuge nötig um die gleiche Dehnung zu erreichen — "
        "der Rumpfwinkel variiert stark je nach Beinlänge, das ist kein Fehler. "
        "Kurze Arme = Stange/Hanteln hängen weiter vom Körper — "
        "beurteile ob die Bewegung aus der Hüfte kommt, nicht ob die Arme perfekt senkrecht hängen. "
        "Eingeschränkte Hamstring-Mobilität ist oft anatomisch bedingt — "
        "Tiefe variiert enorm zwischen Athleten, kein universeller Standard.\n"
        "TOLERANZEN: Knie leicht gebeugt ist NORMAL und korrekt — kein Fehler. "
        "Tiefe variiert mit Hamstring-Mobilität und Beinlänge — nicht jeder erreicht den Boden. "
        "Leichter thorakaler Rundrücken bei schwer akzeptabel — nur lumbaler Rundrücken ist gefährlich.\n"
        "OPTIMIERUNG (kein Score-Abzug): Stange/Hanteln minimal vom Körper weg, "
        "Tiefe minimal eingeschränkt durch Hamstring-Mobilität, "
        "leichte thorakale Rundung bei tiefer Position, "
        "Knie-Beugewinkel minimal mehr als optimal, Kopf minimal nach oben/unten.\n"
        "NIEMALS als Correction: 'Knie zu stark gebeugt' — leichte Kniebeugung ist KORREKTE RDL-Technik. "
        "'Nicht tief genug' wenn Hamstring-Mobilität es limitiert — anatomisch bedingt, kein Fehler. "
        "'Lumbaler Rundrücken' unter weitem Shirt wenn nicht eindeutig sichtbar.\n"
        "SCORING-REGEL RDL: Hüft-Hinge klar erkennbar + Wirbelsäule neutral + Stange/Hanteln nah am Körper "
        "= Haltung und Bewegungsumfang mindestens 16/20.\n"
        "NICHT BEURTEILBAR: Lumbale Rundung unter weitem Shirt/Gürtel. "
        "Hamstring-Dehnung — nicht sichtbar. Tempo."
    ),
    "Hammer Curls": (
        "Fokus-Kriterien: Neutraler Griff (Hammer-Griff, Daumen nach oben) während der gesamten Bewegung, "
        "Ellbogen fest an den Seiten (kein Vorschwingen), volle Extension unten, volle Flexion oben, "
        "neutrale Handgelenke, aufrechter stabiler Oberkörper.\n"
        "ANATOMIE: Lange Arme = größere ROM natürlich. Breite Schultern = Kurzhanteln starten etwas weiter außen — normal. "
        "Kräftige Unterarme = neutrale Handgelenk-Position leichter.\n"
        "BESONDERHEIT HAMMER CURLS: Der neutrale Griff (im Gegensatz zum supinierten Bizeps-Curl-Griff) "
        "betont Brachialis und Brachioradialis stärker. "
        "Alternierend oder gleichzeitig ausführen — beide Varianten sind korrekt.\n"
        "TOLERANZEN: Minimales Vorschwingen der Ellbogen bei schweren Gewichten normal — "
        "nur starkes Körperschwingen ist ein Fehler. "
        "Handgelenk leicht gebeugt ist akzeptabel — nur extreme Beugung korrigieren. "
        "Volle Extension unten ist Richtwert — bei Ellbogen-Problemen leicht gebeugte Startposition ok.\n"
        "OPTIMIERUNG (kein Score-Abzug): Ellbogen minimal nach vorne bei der Flexion, "
        "Handgelenk minimal nicht 100% neutral, Lockout oben minimal nicht vollständig, "
        "leichte Asymmetrie zwischen links und rechts, minimales Körperschwingen.\n"
        "NIEMALS als Correction: 'Grifffehler' wenn Daumen nach oben zeigt — das ist korrekte Hammer-Technik. "
        "'Ellbogen nicht 100% an der Seite' wenn minimal abweichend. "
        "'Asymmetrie' wenn minimal — bei alternierenden Curls normal.\n"
        "SCORING-REGEL HAMMER CURLS: Neutraler Griff + Ellbogen weitgehend stabil + kontrollierte ROM "
        "= Gelenkstellungen und Bewegungsumfang mindestens 16/20.\n"
        "NICHT BEURTEILBAR: Brachialis vs. Bizeps-Aktivierung — nicht sichtbar. "
        "Exakter Griffwinkel unter Handschuhen. Tempo. Griffkraft."
    ),
    "Ausfallschritte": (
        "Fokus-Kriterien: Knie folgt der Fußspitze (vorderes Bein), stabiler Oberkörper, "
        "hinteres Knie sinkt kontrolliert Richtung Boden, Schrittlänge ausreichend.\n"
        "ANATOMIE: Lange Beine = natürlich längerer Schritt nötig — "
        "Schrittlänge variiert stark je nach Körpergröße und Beinlänge, kein fixer Standard. "
        "Lange Femuren = mehr Vorneigen des Oberkörpers für Balance notwendig — kein Fehler. "
        "Langer Torso = andere Schwerpunktlage, leicht mehr Vorneigen für Gleichgewicht normal.\n"
        "TOLERANZEN: Knie DARF über die Zehenspitzen gehen — biomechanisch korrekt. "
        "Leichtes Vorneigen des Oberkörpers bei Glute-Fokus ist korrekte Technik. "
        "Leichtes Wackeln bei schweren Gewichten normal — nur starkes seitliches Ausweichen ist Fehler. "
        "Schrittlänge variiert je nach Körpergröße und Zielmuskel.\n"
        "OPTIMIERUNG (kein Score-Abzug): Schrittlänge minimal zu kurz oder zu lang, "
        "hinteres Knie kommt minimal nicht ganz zum Boden, "
        "leichtes Wackeln bei der Balance, Oberkörper minimal mehr vorgelehnt als optimal, "
        "Knie minimal nach innen ohne klaren Valgus.\n"
        "NIEMALS als Correction: 'Knie geht über Zehenspitzen' — biomechanisch korrekt. "
        "'Oberkörper zu weit vorgelehnt' bei langen Femuren oder Glute-Fokus — normal und korrekt. "
        "'Schrittlänge falsch' — variiert je nach Körpergröße und Zielmuskel.\n"
        "SCORING-REGEL AUSFALLSCHRITTE: Knie folgt Fußspitze + stabiler Oberkörper + gute Tiefe "
        "= Gelenkstellungen und Gesamteindruck mindestens 16/20.\n"
        "NICHT BEURTEILBAR: Knie-Einknicken unter weiter Hose — nur bei klarem sichtbarem Valgus ansprechen. "
        "Tempo. Bodenkontakt des hinteren Knies exakt."
    ),
}

# Muskel-fokus-spezifische Kriterien — überschreiben EXERCISE_CRITERIA wenn Muskel-Fokus gesetzt ist
EXERCISE_CRITERIA_BY_FOCUS: dict[str, dict[str, str]] = {
    "Step Up Kabelzug": {
        "Gesäß / Glutes": (
            "FOKUS GESÄSS — angepasste Kriterien:\n"
            "✓ Oberkörper-Vorbeuge (ca. 30-45°) ist KORREKTE TECHNIK für Glute-Aktivierung — NICHT als Fehler werten.\n"
            "  Bewerte es positiv, wenn der Oberkörper kontrolliert nach vorne geneigt wird (starrer Rücken = Hüfte geht nach hinten).\n"
            "  Kritisiere NUR bei eindeutig sichtbarem Katzenbuckel (Schultern kollabieren, oberer Rücken rundet klar). "
            "Ein starker Vorwärtslean beim Absenken ist bei Glute-Fokus NORMAL und kein Rundrücken. "
            "Bei weiter Kleidung: im Zweifel KEINEN Rundrücken diagnostizieren.\n"
            "✓ Schienbein möglichst vertikal halten.\n"
            "✓ LOCKOUT-REGEL (sehr wichtig): Bei Step Up mit Glute-Fokus und vorgelehtem Oberkörper entstehen "
            "zwei optische Täuschungen:\n"
            "  1. Das KNIE wirkt leicht gebeugt obwohl es gestreckt ist (weite Kleidung + Vorbeuge).\n"
            "  2. Die HÜFTE wirkt leicht gebeugt weil der Oberkörper vorne ist — das ist NORMAL und KORREKT.\n"
            "SCHREIBE NIEMALS eine Correction über: 'Knie nicht vollständig gestreckt', "
            "'Hüfte nicht vollständig gestreckt', 'Lockout fehlt', 'Hüfte bleibt leicht gebeugt', "
            "'vollständige Hüftstreckung nicht erreicht' — all das sind false positives beim Glute-Fokus.\n"
            "Der Lockout ist erreicht wenn das Bein insgesamt gestreckt wirkt. "
            "Nur bei einem KLAREN sichtbaren Knick >30° im Knie oder Hüfte darf es erwähnt werden.\n"
            "✓ Standbein-Regel: Abstoßen vom Standbein NUR als Correction nennen wenn EINDEUTIG sichtbar: "
            "Zeh drückt sich aktiv vom Boden ab UND Körpergewicht verlagert sich sichtbar zum Standbein. "
            "Das natürliche Abheben des Standbeins beim Hochsteigen ist KEIN Abstoßen. "
            "Bei weiter Kleidung und normaler Kameraposition: im Zweifel NICHT erwähnen.\n"
            "✓ Absenk-Tempo: Das Tempo der exzentrischen Phase kann aus statischen Frames NICHT beurteilt werden — "
            "schreibe NIEMALS eine Correction über 'zu schnelles Absenken' oder 'unkontrolliertes Kippen beim Absenken'. "
            "Das Vorlehnen beim Absenken ist bei Glute-Fokus IMMER korrekte Technik — kein Kippen.\n"
            "✓ Knie folgt der Fußspitze.\n"
            "KABEL-SPANNUNG — NIEMALS BEURTEILEN: "
            "Ob der Kabelzug 'tatsächlich Spannung erzeugt', 'aktiv gegen Widerstand arbeitet' oder "
            "'die Hüftstreckung bremst' ist aus einem Video NICHT beurteilbar. "
            "SCHREIBE NIEMALS Corrections über: 'Kabel erzeugt keine sichtbare Spannung', "
            "'Kabelzug scheint wenig Widerstand zu bieten', 'Kabel arbeitet nicht gegen Hüftstreckung', "
            "'Hüfte wird nicht aktiv gegen Kabelwiderstand gestreckt', 'Kabelposition suboptimal für Glute-Reiz'. "
            "Das sind alles nicht-beurteilbare Spekulationen. Bewerte NUR die sichtbare Bewegungsausführung.\n"
            "KABEL-SETUP: Kommentiere Kabel-Befestigung/Höhe maximal als Tipp in naechste_schritte — "
            "NIEMALS als Correction und KEIN Punktabzug.\n"
            "BOX-HÖHE — NIEMALS als ROM-Fehler werten: Die Boxhöhe ist eine Equipment-Entscheidung, kein Technikfehler. "
            "Beurteile den Bewegungsumfang relativ zur verwendeten Box — volle Bewegung auf der Box = volle ROM. "
            "NIEMALS 'Box zu niedrig', 'mehr Tiefe möglich' oder ROM-Abzug wegen Boxhöhe. "
            "Box-Tipps gehören maximal in naechste_schritte.\n"
            "SCORING-REGEL STEP UP GLUTE: Korrekte Vorbeuge + kontrollierte Bewegung + Knie folgt Fußspitze "
            "= Gelenkstellungen, Bewegungsumfang und Gesamteindruck mindestens 16/20.\n"
            "UNTERSCHIED: Vorlehnen (Technik) = bewusstes Neigen mit geradem Rücken. Vorkippen (Fehler) = unkontrolliert, runder Rücken."
        ),
        "Quadrizeps": (
            "FOKUS QUADRIZEPS — angepasste Kriterien:\n"
            "✓ Aufrechter Oberkörper erwünscht — fördert Knie-dominante Bewegung.\n"
            "✓ Knie darf und soll aktiv nach vorne über die Zehenspitzen wandern.\n"
            "✓ Volle Kniestreckung oben (Lockout).\n"
            "✓ Arbeitendes Bein trägt das Gewicht (kein Abstoßen vom Standbein).\n"
            "✓ Kontrolliertes Absenken, Knie folgt der Fußspitze."
        ),
    },
    "Ausfallschritte": {
        "Gesäß / Glutes": (
            "FOKUS GESÄSS — angepasste Kriterien:\n"
            "✓ Oberkörper-Vorbeuge (ca. 15-30°) ist KORREKTE TECHNIK für Glute-Aktivierung — NICHT als Fehler werten.\n"
            "✓ Längerer Schritt nach vorne fördert mehr Hüft-Dominanz — korrekt.\n"
            "✓ Vorderes Knie bleibt hinter oder auf Höhe der Zehenspitze bei langem Schritt — normal.\n"
            "✓ Hinteres Knie sinkt tief Richtung Boden für maximale Hüft-Flexion.\n"
            "NICHT als Fehler: Vorneigen, langes Schritt, tiefes hinteres Knie.\n"
            "Kritisiere NUR bei eindeutigem Katzenbuckel oder starkem seitlichem Ausweichen."
        ),
        "Quadrizeps": (
            "FOKUS QUADRIZEPS — angepasste Kriterien:\n"
            "✓ Aufrechter Oberkörper erwünscht — fördert Knie-dominante Bewegung.\n"
            "✓ Kürzerer Schritt erlaubt mehr Knie-Dominanz.\n"
            "✓ Knie darf und soll aktiv nach vorne über die Zehenspitzen wandern.\n"
            "✓ Volle Kniestreckung beim Hochkommen."
        ),
    },
    "Bulgarian Split Squat": {
        "Gesäß / Glutes": (
            "FOKUS GESÄSS — angepasste Kriterien:\n"
            "✓ Oberkörper-Vorbeuge (ca. 20-40°) ist KORREKTE TECHNIK — NICHT als Fehler werten.\n"
            "  Bewerte es positiv wenn der Oberkörper kontrolliert vorgelehnt wird (mehr Hüft-Flexion = mehr Glute-Dehnung).\n"
            "  Kritisiere NUR bei eindeutig sichtbarem Katzenbuckel (Schultern kollabieren, oberer Rücken rundet klar). "
            "Bei weiter Kleidung: im Zweifel KEINEN Rundrücken diagnostizieren.\n"
            "✓ Vorderer Fuß weiter vorne positioniert (mehr Hüft-Abstand zur Bank).\n"
            "✓ Lockout-Definition bei Glute-Fokus: Das KNIE des Arbeitsbeins ist gestreckt = Lockout erreicht. "
            "Der Oberkörper muss dabei NICHT aufrecht sein — Vorbeuge oben ist bei Glute-Fokus normal.\n"
            "✓ Tiefe: hinteres Knie fast am Boden.\n"
            "✓ Kein seitliches Ausweichen, Balance und Stabilität."
        ),
        "Quadrizeps": (
            "FOKUS QUADRIZEPS — angepasste Kriterien:\n"
            "✓ Aufrechter Oberkörper erwünscht.\n"
            "✓ Vorderer Fuß eher näher unter dem Körper (mehr Knie-dominante Bewegung).\n"
            "✓ Knie darf aktiv nach vorne über die Zehenspitzen wandern.\n"
            "✓ Volle Kniestreckung oben.\n"
            "✓ Tiefe: hinteres Knie fast am Boden, kein seitliches Ausweichen."
        ),
    },
}


_client: anthropic.AsyncAnthropic | None = None


def get_client() -> anthropic.AsyncAnthropic:
    """Ein wiederverwendeter Async-Client (hält Verbindungen offen, blockiert den Server nicht)."""
    global _client
    if _client is None:
        _client = anthropic.AsyncAnthropic(api_key=os.getenv("ANTHROPIC_API_KEY"), timeout=120.0)
    return _client


def _scale_filter(max_side: int) -> str:
    """ffmpeg-Filter: längste Seite = max_side, Seitenverhältnis bleibt (Hoch- und Querformat)."""
    return (
        f"scale='if(gt(iw,ih),{max_side},-2)':'if(gt(iw,ih),-2,{max_side})'"
    )


def _get_duration(video_path: str) -> float:
    """Get video duration in seconds."""
    result = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            video_path,
        ],
        capture_output=True, text=True, timeout=30,
    )
    return float(result.stdout.strip())


def _frame_diff(path1: str, path2: str) -> float:
    """Calculate mean pixel difference between two frames (no numpy needed)."""
    from PIL import Image
    img1 = Image.open(path1).convert("L").resize((80, 60))
    img2 = Image.open(path2).convert("L").resize((80, 60))
    p1, p2 = list(img1.getdata()), list(img2.getdata())
    return sum(abs(a - b) for a, b in zip(p1, p2)) / len(p1)


def _extract_frames(video_path: str, duration: float, num_frames: int = NUM_FRAMES) -> list[tuple[float, str]]:
    """Wählt Bilder an den Umkehrpunkten der Bewegung.

    Vorher wurden Bilder mit wenig Bewegung gewählt – das waren fast immer die Pausen in der
    Startposition, die tiefste Position fehlte. Jetzt:
    1. Viele kleine Kandidatenbilder in EINEM ffmpeg-Aufruf (ca. 4 pro Sekunde)
    2. Pro Kandidat: wie stark weicht das Bild von der Startposition (erstes Bild) ab?
    3. Die stärksten Abweichungen (lokale Maxima, zeitlich verteilt) = Umkehrpunkte am anderen
       Ende der Bewegung (z.B. tiefster Punkt der Kniebeuge, oberster Punkt beim Klimmzug)
    4. Dazu erstes + letztes Bild, Rest möglichst gleichmäßig über das Video verteilt
    5. Ausgewählte Bilder in voller Auflösung neu extrahieren

    Returns list of (timestamp_seconds, base64_jpeg).
    """
    NUM_CANDIDATES = int(min(60, max(num_frames * 3, duration * 4)))

    with tempfile.TemporaryDirectory() as tmp_dir:
        # Step 1: All candidates in a single ffmpeg pass (statt 18 einzelne Prozesse)
        fps = NUM_CANDIDATES / max(duration, 0.1)
        subprocess.run(
            ["ffmpeg", "-i", video_path, "-vf", f"fps={fps:.4f},scale=160:-2",
             "-q:v", "5", "-frames:v", str(NUM_CANDIDATES),
             os.path.join(tmp_dir, "cand_%03d.jpg"), "-y"],
            capture_output=True, timeout=60,
        )
        candidate_paths = []
        for i, path in enumerate(sorted(glob.glob(os.path.join(tmp_dir, "cand_*.jpg")))):
            timestamp = min((i + 0.5) / fps, max(duration - 0.05, 0))
            candidate_paths.append((i, timestamp, path))

        if len(candidate_paths) < num_frames:
            # Fallback: evenly spaced if candidates failed
            candidate_paths = []
            for i in range(num_frames):
                timestamp = duration * (i + 0.5) / num_frames
                candidate_paths.append((i, timestamp, None))

        n = len(candidate_paths)
        if candidate_paths[0][2] is None:
            selected = candidate_paths
        else:
            # Step 2: Abweichung jedes Kandidaten von der Startposition
            ref = candidate_paths[0][2]
            dev = [0.0] + [_frame_diff(ref, p) for _, _, p in candidate_paths[1:]]

            # Step 3: lokale Maxima der Abweichung = Umkehrpunkte, die stärksten zuerst,
            # mit Mindestabstand, damit sie aus verschiedenen Wiederholungen stammen
            peaks = [
                k for k in range(1, n - 1)
                if dev[k] >= dev[k - 1] and dev[k] >= dev[k + 1]
            ]
            peaks.sort(key=lambda k: -dev[k])
            min_gap = 0.8  # Sekunden
            chosen = {0, n - 1}
            for k in peaks:
                if len(chosen) >= num_frames - 1:  # ein Platz bleibt für Verteilung
                    break
                if all(abs(candidate_paths[k][1] - candidate_paths[c][1]) >= min_gap for c in chosen if c not in (0, n - 1)):
                    chosen.add(k)
            # Step 4: Rest gleichmäßig verteilen (größter zeitlicher Abstand zu den gewählten)
            while len(chosen) < min(num_frames, n):
                best = max(
                    (k for k in range(n) if k not in chosen),
                    key=lambda k: min(abs(candidate_paths[k][1] - candidate_paths[c][1]) for c in chosen),
                )
                chosen.add(best)
            selected = [candidate_paths[k] for k in sorted(chosen)]

        # Step 4: Re-extract selected frames at full resolution
        frames: list[tuple[float, str]] = []
        for rank, (i, timestamp, _) in enumerate(selected):
            frame_path = os.path.join(tmp_dir, f"frame_{rank:02d}.jpg")
            subprocess.run(
                ["ffmpeg", "-ss", f"{timestamp:.3f}", "-i", video_path,
                 "-vframes", "1", "-q:v", "3", "-vf", _scale_filter(FRAME_MAX_SIDE), frame_path, "-y"],
                capture_output=True, timeout=60,
            )
            if os.path.exists(frame_path):
                with open(frame_path, "rb") as f:
                    frames.append((timestamp, base64.standard_b64encode(f.read()).decode("utf-8")))

    return frames


async def analyze_exercise(video_path: str, exercise_type: str, muscle_focus: str | None = None) -> dict:
    """Extract frames from video, analyze with Claude."""
    # Validate video duration (ffmpeg/ffprobe laufen im Thread → Server bleibt reaktiv)
    duration = await asyncio.to_thread(_get_duration, video_path)
    if duration > MAX_VIDEO_DURATION:
        raise ValueError(
            f"Video zu lang ({duration:.0f}s). Maximum: {MAX_VIDEO_DURATION:.0f} Sekunden. "
            "Bitte filme einen kurzen Clip mit 2-3 Wiederholungen."
        )

    client = get_client()
    frames = await asyncio.to_thread(_extract_frames, video_path, duration)
    if not frames:
        raise ValueError("Aus dem Video konnten keine Bilder gelesen werden. Bitte lade ein anderes Video hoch.")

    content = []
    for i, (timestamp, frame_b64) in enumerate(frames):
        content.append({
            "type": "text",
            "text": f"Bild {i + 1} von {len(frames)} (Sekunde {timestamp:.1f} von {duration:.1f}):",
        })
        content.append({
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/jpeg",
                "data": frame_b64,
            },
        })

    # Exercise-specific criteria — muskel-fokus-spezifisch wenn vorhanden
    focus_criteria = EXERCISE_CRITERIA_BY_FOCUS.get(exercise_type, {}).get(muscle_focus or "", "")
    exercise_criteria = focus_criteria or EXERCISE_CRITERIA.get(exercise_type, "")
    # Alte "mindestens 16/20"-Regeln stammen aus dem Punkte-Schätzen und passen nicht zum Abzugssystem
    exercise_criteria = "\n".join(
        line for line in exercise_criteria.split("\n") if not line.startswith("SCORING-REGEL")
    )
    criteria_block = f"\nÜBUNGSSPEZIFISCHE KRITERIEN für {exercise_type}:\n{exercise_criteria}\n\n" if exercise_criteria else ""
    catalog_block = f"FEHLERKATALOG für {exercise_type} (id [Kategorie, Abzug]: woran erkennbar):\n{katalog_text(exercise_type)}\n\n"

    focus_line = (
        f"MUSKEL-FOKUS (vom Nutzer gewählt): {muscle_focus}\n"
        f"Der Nutzer möchte bewusst den {muscle_focus} trainieren. Passe deine Analyse entsprechend an: "
        f"Bewerte die Technik primär danach, ob sie optimal für den {muscle_focus} ist. "
        f"Weise explizit auf Form-Anpassungen hin, die den {muscle_focus} besser aktivieren.\n\n"
        if muscle_focus else ""
    )

    content.append({
        "type": "text",
        "text": (
            f"ÜBUNG (vom Nutzer festgelegt): {exercise_type}\n"
            f"{focus_line}"
            f"{criteria_block}"
            f"{catalog_block}"
            f"Die {len(frames)} Bilder oben stammen aus einem {duration:.1f}-Sekunden-Video von {exercise_type}. "
            "Sie wurden bevorzugt an den Umkehrpunkten der Bewegung (oben/unten) gewählt und sind chronologisch sortiert.\n\n"

            "### SCHRITT 0: IST DAS VIDEO BEWERTBAR?\n"
            "Setze bewertbar=false NUR, wenn eine ehrliche Bewertung nicht möglich ist, z.B.:\n"
            "- der Athlet ist auf den meisten Bildern nicht oder nur teilweise zu sehen "
            "(für die Übung entscheidende Körperteile abgeschnitten oder verdeckt),\n"
            "- die Bilder sind so dunkel, unscharf oder weit weg, dass die Gelenke nicht erkennbar sind,\n"
            "- es ist keine einzige vollständige Wiederholung erkennbar,\n"
            "- die Perspektive lässt KEINEN der wichtigsten Katalog-Punkte beurteilen.\n"
            "Ein nicht idealer Winkel, bei dem die meisten Punkte beurteilbar sind, ist KEIN Grund — "
            "dann bewerten und den Kamera-Tipp in 'overall' als Nebensatz nennen. "
            "Bei bewertbar=false: in nicht_bewertbar_grund kurz sagen, was fehlt und wie neu filmen "
            "(z.B. 'von der Seite, ganzer Körper im Bild, gutes Licht'). Die übrigen Felder dann knapp halten, abzuege leer.\n\n"

            f"### SCHRITT 0.5: ÜBUNGS-VERIFIKATION (PFLICHT vor der Analyse)\n"
            f"Prüfe ob das Video tatsächlich '{exercise_type}' zeigt.\n"
            f"Definiere zuerst intern die 3 wichtigsten Erkennungsmerkmale von {exercise_type} "
            f"(z.B. Startposition, Gerät, Bewegungsrichtung, Körperhaltung).\n"
            f"Vergleiche dann was du im Video siehst.\n\n"
            f"FALSCHE ÜBUNG — STRENGE REGEL:\n"
            f"Wenn das Video eine ANDERE Übung zeigt als '{exercise_type}', auch wenn sie ähnlich aussieht "
            f"(z.B. Face Pulls statt Seitheben, Kreuzheben statt RDL, Bankdrücken statt Schrägbank), dann:\n"
            f"- Setze falsche_uebung=true (der Score wird dann automatisch auf maximal 30 begrenzt)\n"
            f"- Schreibe in 'overall' klar: welche Übung gezeigt wird, was die Unterschiede zu {exercise_type} sind\n"
            f"- Erkläre in 'naechste_schritte' was der Nutzer stattdessen tun soll\n"
            f"- KEINE normale Technik-Analyse — nur Übungs-Erklärung\n"
            f"Typische Verwechslungspaare die ALLE als falsche Übung gewertet werden müssen:\n"
            f"Face Pulls ↔ Seitheben (Zugrichtung komplett anders), "
            f"Kreuzheben ↔ RDL (Kniebeugung und ROM), "
            f"Kniebeuge ↔ Front/Zercher Squat (Stangen-Position), "
            f"Klimmzüge ↔ Chin-Ups (Griffrichtung), "
            f"Bankdrücken ↔ Schrägbankdrücken (Bankwinkel), "
            f"Hip Thrust ↔ Glute Bridge (Bank vs. Boden).\n\n"

            "### SCHRITT 1: BIOMECHANISCHE ANALYSE\n"
            f"Analysiere die Technik von {exercise_type}. "
            "WICHTIG: Nenne NIEMALS Bild-/Frame-Nummern oder Sekundenangaben in deiner Antwort — der Nutzer sieht keine Einzelbilder.\n"
            "Untersuche systematisch:\n"
            "- Körperhaltung und Wirbelsäulenposition\n"
            "- Gelenkstellungen in jeder Bewegungsphase\n"
            "- Bewegungsumfang (ROM)\n"
            "- Symmetrie und Ausweichbewegungen\n"
            "- Core-Spannung und Stabilität\n"
            "- Bewegungsfluss (sichtbarer Schwung, Kontrolle der Positionen — Tempo ist aus Einzelbildern nicht beurteilbar)\n"
            "- Konsistenz über alle sichtbaren Wiederholungen\n\n"

            "### SCHRITT 2: ABZÜGE EINTRAGEN\n"
            "Gehe den Fehlerkatalog Punkt für Punkt durch. Für jeden Fehler, den du auf den Bildern siehst: "
            "Eintrag in 'abzuege' mit fehler_id, Kategorie aus dem Katalog, sicherheit, konkretem Beleg und Korrektur. "
            "Was du nicht siehst, trägst du nicht ein. Den Score rechnet das System.\n\n"
            f"Bei 'exercise_detected': exakt '{exercise_type}', wenn die Übung stimmt, sonst der echte Name der gezeigten Übung."
        ),
    })

    try:
        response = await client.messages.parse(
            model=MODEL,
            max_tokens=16000,  # Denken zählt mit — Puffer, damit die Antwort nie abgeschnitten wird
            thinking={"type": "adaptive"},
            output_config={"effort": EFFORT},
            output_format=AnalysisResult,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": content}],
        )
    except anthropic.RateLimitError:
        logger.warning("Claude rate limit bei Analyse")
        raise ValueError("Gerade sind sehr viele Analysen gleichzeitig unterwegs. Bitte versuche es in einer Minute erneut.")
    except anthropic.APIStatusError as e:
        logger.error("Claude API-Fehler %s: %s", e.status_code, e.message)
        raise ValueError("Die KI-Analyse ist gerade nicht erreichbar. Bitte versuche es erneut.")
    except anthropic.APIConnectionError:
        logger.error("Keine Verbindung zur Claude API")
        raise ValueError("Die KI-Analyse ist gerade nicht erreichbar. Bitte versuche es erneut.")

    _log_usage(response, exercise_type)

    if response.stop_reason == "refusal":
        logger.warning("Analyse abgelehnt: %s", response.stop_details)
        raise ValueError("Dieses Video konnte nicht analysiert werden. Bitte lade ein anderes Übungsvideo hoch.")
    if response.stop_reason == "max_tokens" or response.parsed_output is None:
        raise ValueError("Die KI-Analyse konnte nicht verarbeitet werden. Bitte versuche es erneut.")

    parsed = response.parsed_output
    if not parsed.bewertbar:
        grund = parsed.nicht_bewertbar_grund.strip() or "Auf den Bildern ist die Bewegung nicht klar genug zu erkennen."
        raise ValueError(
            f"Dieses Video lässt sich nicht zuverlässig bewerten. {grund} "
            "Die Analyse wurde nicht auf dein Kontingent angerechnet."
        )

    return _build_result(parsed, exercise_type)


def _build_result(parsed: AnalysisResult, exercise_type: str) -> dict:
    """Rechnet aus den gefundenen Fehlern den Score aus – mit festen Punkten aus dem Katalog.

    Das Ergebnis hat dieselbe Form wie früher (teilscores, corrections, naechste_schritte mit
    score_potenzial), damit Frontend und gespeicherte Analysen unverändert funktionieren.
    """
    katalog = {fid: (kat, pkt) for fid, kat, pkt, _ in katalog_fuer(exercise_type)}

    zaehlt: list[dict] = []   # eindeutige Fehler → kosten Punkte
    hinweise: list[dict] = []  # vermutete Fehler → nur Hinweis, kein Abzug
    gesehen: set[str] = set()
    for a in parsed.abzuege:
        if a.fehler_id in gesehen:
            continue
        if a.fehler_id in katalog:
            kategorie, punkte = katalog[a.fehler_id]
        elif a.fehler_id in SONSTIGE:
            kategorie, punkte = a.kategorie, SONSTIGE[a.fehler_id]
        else:
            logger.warning("Unbekannte fehler_id %r bei %s – ignoriert", a.fehler_id, exercise_type)
            continue
        gesehen.add(a.fehler_id)
        eintrag = {
            "fehler_id": a.fehler_id,
            "kategorie": kategorie,
            "punkte": punkte,
            "beleg": a.beleg,
            "korrektur": a.korrektur,
        }
        (zaehlt if a.sicherheit == "eindeutig" else hinweise).append(eintrag)

    teilscores = {k: 20 for k in TEILSCORE_KEYS}
    for e in zaehlt:
        teilscores[e["kategorie"]] = max(0, teilscores[e["kategorie"]] - e["punkte"])
    feinschliff = [{"kategorie": f.kategorie, "beobachtung": f.beobachtung} for f in parsed.feinschliff[:3]]
    for f in feinschliff:
        teilscores[f["kategorie"]] = max(0, teilscores[f["kategorie"]] - 1)
    if parsed.falsche_uebung:
        teilscores = {k: min(v, 6) for k, v in teilscores.items()}
    # Höchstwert 99 (100 gibt es nicht) – jeder Abzug zählt ab 99, sonst ginge ein −1 im Deckel unter
    score = max(0, sum(teilscores.values()) - 1)

    zaehlt.sort(key=lambda e: -e["punkte"])
    punkte_von = {e["fehler_id"]: e["punkte"] for e in zaehlt}
    naechste = []
    for s in parsed.naechste_schritte:
        gewinn = sum(punkte_von.get(fid, 0) for fid in set(s.behebt))
        naechste.append({
            "tipp": s.tipp,
            "score_potenzial": f"+{gewinn} Punkte" if gewinn else "Feinschliff",
        })

    return {
        "exercise_detected": parsed.exercise_detected,
        "teilscores": teilscores,
        "score": score,
        "overall": parsed.overall,
        "positives": parsed.positives,
        "corrections": [{"fehler": e["beleg"], "korrektur": e["korrektur"]} for e in zaehlt[:3]],
        "verletzungsrisiko": parsed.verletzungsrisiko,
        "cue": parsed.cue,
        "naechste_schritte": naechste,
        # Neu: nachvollziehbare Abzüge (für spätere Anzeige und Auswertung)
        "abzuege": zaehlt,
        "hinweise": hinweise,
        "feinschliff": feinschliff,
        "bewertung_version": 2,
    }


def _log_usage(response, exercise_type: str) -> None:
    """Loggt Tokens + geschätzte Kosten pro Analyse — so siehst du, was eine Analyse wirklich kostet."""
    u = response.usage
    cache_read = getattr(u, "cache_read_input_tokens", 0) or 0
    cache_write = getattr(u, "cache_creation_input_tokens", 0) or 0
    cost = (
        u.input_tokens * PRICE_INPUT
        + u.output_tokens * PRICE_OUTPUT
        + cache_read * PRICE_CACHE_READ
        + cache_write * PRICE_CACHE_WRITE
    ) / 1_000_000
    logger.info(
        "Analyse %s | in=%d out=%d cache_read=%d cache_write=%d | ~$%.4f",
        exercise_type, u.input_tokens, u.output_tokens, cache_read, cache_write, cost,
    )
