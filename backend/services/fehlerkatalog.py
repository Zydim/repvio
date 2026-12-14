"""Fester Fehlerkatalog pro Übung.

Die KI wählt nur aus, welche Fehler EINDEUTIG im Video zu sehen sind.
Die Punkte stehen hier fest – der Code rechnet den Score aus, nicht die KI.
Dadurch sind Ergebnisse reproduzierbar und zwischen Analysen vergleichbar.

Schweregrade (Abzug in der jeweiligen Kategorie, jede Kategorie hat 20 Punkte):
  LEICHT    = 3  – kostet etwas Effektivität, kein Risiko
  TECHNISCH = 6  – deutlicher Technikfehler, reduziert Wirkung merklich
  KRITISCH  = 12 – direkte Verletzungsgefahr oder Bewegung grundlegend falsch
"""

LEICHT, TECHNISCH, KRITISCH = 3, 6, 12

KATEGORIEN = {
    "haltung": "Haltung & Wirbelsäule",
    "gelenke": "Gelenkstellungen",
    "rom": "Bewegungsumfang",
    "bewegungsfluss": "Bewegungsfluss",
    "gesamteindruck": "Gesamteindruck",
}

# (id, kategorie, punkte, woran man den Fehler erkennt)
Fehler = tuple[str, str, int, str]

_BANK: list[Fehler] = [
    ("gesaess_hebt_ab", "haltung", TECHNISCH, "Gesäß hebt beim Drücken deutlich von der Bank ab"),
    ("schultern_rollen_vor", "haltung", LEICHT, "Schultern rollen oben sichtbar nach vorne von der Bank weg, keine Schulterblatt-Spannung"),
    ("ellbogen_90_grad", "gelenke", TECHNISCH, "Ellbogen stehen in der unteren Position fast im 90°-Winkel seitlich vom Körper ab"),
    ("handgelenk_abgeknickt", "gelenke", LEICHT, "Handgelenke sind deutlich nach hinten abgeknickt, Stange liegt nicht über dem Unterarm"),
    ("stange_stoppt_hoch", "rom", TECHNISCH, "Stange stoppt in allen Wiederholungen deutlich (mehrere Zentimeter) über der Brust"),
    ("kein_lockout", "rom", LEICHT, "Arme werden oben deutlich nicht gestreckt (klar sichtbarer Knick über 30°)"),
    ("stange_prellt", "bewegungsfluss", TECHNISCH, "Stange federt sichtbar von der Brust ab (Brust wird als Sprungbrett genutzt)"),
    ("stange_schief", "gesamteindruck", TECHNISCH, "Stange ist deutlich schief, eine Seite hinkt klar hinterher"),
    ("fuesse_instabil", "gesamteindruck", LEICHT, "Füße heben ab oder rutschen während des Satzes"),
]

_ZUG_VERTIKAL: list[Fehler] = [
    ("kein_ganzer_hang", "rom", TECHNISCH, "Arme werden unten deutlich nicht gestreckt (Knick über 30°) – halbe Wiederholungen"),
    ("oben_deutlich_zu_kurz", "rom", LEICHT, "Wiederholung endet weit unter der Stange (Augen bleiben unter Stangenhöhe)"),
    ("kipping", "bewegungsfluss", TECHNISCH, "Deutlicher Schwung aus Hüfte oder Beinen treibt die Bewegung an"),
    ("schultern_an_ohren", "haltung", LEICHT, "Schultern hängen oben passiv an den Ohren statt nach unten gezogen zu sein"),
    ("kinn_gereckt", "haltung", LEICHT, "Kinn wird deutlich nach vorne/oben gereckt, um die Stange zu erreichen"),
    ("seitlich_ungleich", "gesamteindruck", LEICHT, "Körper zieht deutlich schief, eine Seite kommt klar früher hoch"),
]

_KNIEBEUGE_BASIS: list[Fehler] = [
    ("rundruecken_unten", "haltung", KRITISCH, "Unterer Rücken rundet in der Tiefe eindeutig ein (deutlicher Butt-Wink, Becken kippt klar ab)"),
    ("knie_valgus", "gelenke", KRITISCH, "Knie fallen beim Hochkommen eindeutig nach innen (klarer Valgus)"),
    ("zu_flach", "rom", TECHNISCH, "Hüftfalte bleibt in allen Wiederholungen deutlich über Kniehöhe (klar über parallel)"),
    ("fersen_heben", "gelenke", LEICHT, "Fersen heben sichtbar vom Boden ab"),
    ("seitliche_verschiebung", "gesamteindruck", LEICHT, "Körper verschiebt sich beim Hochkommen deutlich zu einer Seite"),
]

FEHLERKATALOG: dict[str, list[Fehler]] = {
    "Bankdrücken": _BANK,
    "Schrägbankdrücken": _BANK,
    "Dips": [
        ("zu_flach", "rom", TECHNISCH, "Schulter bleibt am tiefsten Punkt deutlich über Ellbogenhöhe (Oberarm weit über parallel)"),
        ("kein_lockout", "rom", LEICHT, "Arme werden oben deutlich nicht gestreckt (Knick über 30°)"),
        ("schultern_hochgezogen", "haltung", TECHNISCH, "Schultern sind in der Tiefe deutlich zu den Ohren hochgezogen"),
        ("schulter_kippt_vor", "gelenke", TECHNISCH, "Schulter kippt in der Tiefe stark nach vorne-unten, Schulterkopf weit vor dem Ellbogen"),
        ("ellbogen_weit_aussen", "gelenke", LEICHT, "Ellbogen zeigen deutlich zur Seite statt nach hinten"),
        ("schwung", "bewegungsfluss", TECHNISCH, "Deutlicher Schwung mit Beinen oder Oberkörper treibt die Bewegung an"),
        ("seitlich_ungleich", "gesamteindruck", LEICHT, "Körper hängt deutlich schief, eine Seite drückt klar früher"),
    ],
    "Klimmzüge": _ZUG_VERTIKAL,
    "Chin-Ups": _ZUG_VERTIKAL,
    "Muscle-Ups": [
        ("chicken_wing", "gelenke", TECHNISCH, "Ein Arm kommt deutlich vor dem anderen über die Stange (Chicken Wing)"),
        ("ellbogen_ausgestellt", "gelenke", LEICHT, "Ellbogen stehen beim Übergang weit zur Seite ab"),
        ("dip_fehlt", "rom", TECHNISCH, "Nach dem Übergang wird nicht oben ausgedrückt – Athlet bleibt über der Stange hängen"),
        ("kein_lockout_oben", "rom", LEICHT, "Arme werden oben deutlich nicht gestreckt"),
        ("kein_ganzer_hang", "rom", LEICHT, "Arme werden unten deutlich nicht gestreckt"),
        ("chaotischer_schwung", "bewegungsfluss", TECHNISCH, "Unkontrollierter Schwung, Beine schlagen deutlich aus (mehr als normales Kipping)"),
    ],
    "Seitheben Kabelturm": [
        ("oberkoerper_schwung", "bewegungsfluss", TECHNISCH, "Oberkörper schwingt deutlich, um das Gewicht hochzubringen"),
        ("zu_tief", "rom", TECHNISCH, "Arm bleibt am höchsten Punkt deutlich unter Schulterhöhe"),
        ("arm_stark_gebeugt", "gelenke", LEICHT, "Ellbogen ist deutlich stärker als 60° gebeugt – wird zum Rudern"),
        ("schulter_hochgezogen", "haltung", LEICHT, "Schulter wird beim Heben deutlich Richtung Ohr gezogen"),
        ("lehnt_weg", "haltung", LEICHT, "Oberkörper lehnt sich deutlich vom Kabel weg"),
    ],
    "Schulterpress Kurzhantel": [
        ("hohlkreuz_stark", "haltung", TECHNISCH, "Deutliches Zurücklehnen mit starkem Hohlkreuz beim Drücken"),
        ("zu_kurz_unten", "rom", TECHNISCH, "Kurzhanteln bleiben unten deutlich über Ohrhöhe"),
        ("kein_lockout", "rom", LEICHT, "Arme werden oben deutlich nicht gestreckt"),
        ("ellbogen_versetzt", "gelenke", LEICHT, "Ellbogen stehen unten deutlich vor oder hinter den Handgelenken"),
        ("schwung_beine", "bewegungsfluss", TECHNISCH, "Schwung aus den Beinen hilft deutlich beim Drücken"),
        ("seitlich_ungleich", "gesamteindruck", LEICHT, "Eine Hantel kommt deutlich später oben an"),
    ],
    "Front Squat": [
        *_KNIEBEUGE_BASIS,
        ("ellbogen_fallen", "gelenke", TECHNISCH, "Ellbogen fallen deutlich nach unten, Stange rollt nach vorne"),
        ("oberkoerper_kippt", "haltung", TECHNISCH, "Oberkörper kippt deutlich nach vorne (für Front Squat klar zu flach)"),
    ],
    "Zercher Squat": [
        *_KNIEBEUGE_BASIS,
        ("oberkoerper_kippt", "haltung", TECHNISCH, "Oberkörper kippt deutlich nach vorne, Stange zieht den Athleten mit"),
    ],
    "Kniebeuge": [
        *_KNIEBEUGE_BASIS,
        ("huefte_schiesst_hoch", "bewegungsfluss", TECHNISCH, "Hüfte steigt beim Hochkommen deutlich schneller als die Schultern (Good-Morning-Squat)"),
    ],
    "Kreuzheben": [
        ("lumbaler_rundruecken", "haltung", KRITISCH, "Unterer Rücken ist beim Ziehen eindeutig rund"),
        ("ueberstreckung_oben", "haltung", LEICHT, "Starkes Zurücklehnen mit Hohlkreuz im Lockout"),
        ("stange_weg_vom_koerper", "gelenke", TECHNISCH, "Stange entfernt sich deutlich von den Beinen (sichtbare Lücke von der Seite)"),
        ("arme_ziehen", "gelenke", LEICHT, "Arme werden beim Abheben sichtbar gebeugt"),
        ("kein_lockout", "rom", LEICHT, "Hüfte wird oben deutlich nicht gestreckt"),
        ("huefte_schiesst_hoch", "bewegungsfluss", TECHNISCH, "Hüfte schießt zuerst hoch, Stange bleibt am Boden – wird zum Beinstrecken"),
    ],
    "Rumänisches Kreuzheben": [
        ("lumbaler_rundruecken", "haltung", KRITISCH, "Unterer Rücken ist in der Tiefe eindeutig rund"),
        ("ueberstreckung_oben", "haltung", LEICHT, "Starkes Zurücklehnen mit Hohlkreuz oben"),
        ("kniebeuge_statt_hinge", "gelenke", TECHNISCH, "Bewegung kommt deutlich aus den Knien, Hüfte geht kaum nach hinten"),
        ("stange_weg_vom_koerper", "gelenke", LEICHT, "Gewicht hängt deutlich vor den Beinen statt nah daran"),
    ],
    "Hip Thrust": [
        ("kein_lockout", "rom", TECHNISCH, "Hüfte bleibt oben deutlich unter der Linie Knie–Schulter"),
        ("hohlkreuz_oben", "haltung", TECHNISCH, "Oben deutliches Hohlkreuz: Rippen heben sich, Bewegung kommt aus dem Rücken statt aus der Hüfte"),
        ("knie_fallen_innen", "gelenke", TECHNISCH, "Knie fallen eindeutig nach innen"),
        ("fuesse_falsch", "gelenke", LEICHT, "Schienbein oben deutlich schräg (Füße klar zu weit vorne oder hinten)"),
        ("rutscht_auf_bank", "gesamteindruck", LEICHT, "Oberkörper rutscht auf der Bank sichtbar hin und her"),
        ("seitlich_ungleich", "gesamteindruck", LEICHT, "Hüfte kippt deutlich zu einer Seite"),
    ],
    "Face Pulls Kabelturm": [
        ("ellbogen_tief", "gelenke", TECHNISCH, "Ellbogen bleiben deutlich unter Schulterhöhe – wird zum Rudern"),
        ("zu_kurz", "rom", TECHNISCH, "Seil kommt deutlich nicht bis zum Gesicht"),
        ("oberkoerper_schwung", "bewegungsfluss", TECHNISCH, "Oberkörper lehnt sich deutlich zurück, um das Gewicht zu ziehen"),
        ("schultern_hoch", "haltung", LEICHT, "Schultern werden deutlich Richtung Ohren gezogen"),
    ],
    "Step Up Kabelzug": [
        ("abstossen_standbein", "bewegungsfluss", TECHNISCH, "Eindeutiges aktives Abdrücken vom Standbein (Zehen drücken ab, Gewicht verlagert sich sichtbar)"),
        ("knie_valgus", "gelenke", TECHNISCH, "Knie des Arbeitsbeins fällt eindeutig nach innen"),
        ("rundruecken", "haltung", TECHNISCH, "Eindeutiger Katzenbuckel – Schultern kollabieren nach vorne"),
        ("kein_lockout", "rom", LEICHT, "Bein wird oben klar nicht gestreckt (Knick über 30°)"),
        ("wackeln", "gesamteindruck", LEICHT, "Starkes seitliches Wackeln, Athlet muss sich deutlich ausbalancieren"),
    ],
    "Bulgarian Split Squat": [
        ("zu_flach", "rom", TECHNISCH, "Hinteres Knie bleibt in allen Wiederholungen weit über dem Boden (mehr als eine halbe Schienbeinlänge)"),
        ("knie_valgus", "gelenke", TECHNISCH, "Vorderes Knie fällt eindeutig nach innen"),
        ("ferse_hebt", "gelenke", LEICHT, "Ferse des vorderen Fußes hebt sichtbar ab"),
        ("rundruecken", "haltung", TECHNISCH, "Eindeutiger Katzenbuckel – Schultern kollabieren nach vorne"),
        ("abstossen_hinten", "bewegungsfluss", LEICHT, "Hinteres Bein drückt sichtbar mit nach oben"),
        ("seitliches_ausweichen", "gesamteindruck", TECHNISCH, "Hüfte oder Knie weichen deutlich zur Seite aus"),
    ],
    "Ausfallschritte": [
        ("zu_flach", "rom", TECHNISCH, "Hinteres Knie bleibt weit über dem Boden"),
        ("knie_valgus", "gelenke", TECHNISCH, "Vorderes Knie fällt eindeutig nach innen"),
        ("ferse_hebt", "gelenke", LEICHT, "Ferse des vorderen Fußes hebt sichtbar ab"),
        ("rundruecken", "haltung", TECHNISCH, "Eindeutiger Katzenbuckel – Schultern kollabieren nach vorne"),
        ("seitliches_ausweichen", "gesamteindruck", TECHNISCH, "Deutliches Wackeln oder seitliches Ausweichen"),
    ],
    "Rudern Kabelzug": [
        ("rundruecken", "haltung", TECHNISCH, "Rücken rundet beim Nach-vorne-Gehen eindeutig ein"),
        ("schultern_hoch", "haltung", LEICHT, "Schultern werden beim Ziehen deutlich hochgezogen"),
        ("oberkoerper_schwung", "bewegungsfluss", TECHNISCH, "Starker Oberkörperschwung zieht das Gewicht (Rücken als Hebel)"),
        ("zu_kurz", "rom", LEICHT, "Griff kommt deutlich nicht bis zum Bauch"),
        ("ellbogen_weit", "gelenke", LEICHT, "Ellbogen stehen deutlich vom Körper ab, obwohl enger Griff"),
    ],
    "Hammer Curls": [
        ("oberkoerper_schwung", "bewegungsfluss", TECHNISCH, "Oberkörper schwingt deutlich mit, um die Hanteln hochzubringen"),
        ("ellbogen_wandern", "gelenke", TECHNISCH, "Ellbogen wandern beim Hochcurlen deutlich nach vorne"),
        ("griff_nicht_neutral", "gelenke", LEICHT, "Griff ist nicht neutral (Daumen zeigt nicht nach oben)"),
        ("handgelenk_abgeknickt", "gelenke", LEICHT, "Handgelenke sind deutlich abgeknickt"),
        ("teilwiederholungen", "rom", LEICHT, "Arme werden unten deutlich nicht gestreckt oder oben nicht ganz gebeugt"),
    ],
}

# Für Übungen ohne eigenen Katalog
ALLGEMEIN: list[Fehler] = [
    ("rundruecken", "haltung", KRITISCH, "Wirbelsäule rundet unter Last eindeutig ein"),
    ("gelenk_weicht_aus", "gelenke", TECHNISCH, "Ein Gelenk weicht deutlich aus der Bewegungsrichtung aus (z.B. Knie nach innen)"),
    ("teilwiederholungen", "rom", TECHNISCH, "Bewegungsumfang ist deutlich verkürzt"),
    ("schwung", "bewegungsfluss", TECHNISCH, "Deutlicher Schwung ersetzt Muskelarbeit"),
    ("instabil", "gesamteindruck", LEICHT, "Deutliches Wackeln oder Ungleichgewicht"),
]

# Für einen eindeutig sichtbaren Fehler, der nicht im Katalog steht
SONSTIGE: dict[str, int] = {
    "sonstiges_leicht": LEICHT,
    "sonstiges_technisch": TECHNISCH,
    "sonstiges_kritisch": KRITISCH,
}


def katalog_fuer(exercise: str) -> list[Fehler]:
    return FEHLERKATALOG.get(exercise, ALLGEMEIN)


def katalog_text(exercise: str) -> str:
    zeilen = [
        f"- {fid} [{KATEGORIEN[kat]}, −{pkt}]: {beschreibung}"
        for fid, kat, pkt, beschreibung in katalog_fuer(exercise)
    ]
    zeilen += [
        f"- {fid} [Kategorie frei wählbar, −{pkt}]: eindeutig sichtbarer Fehler, der oben nicht steht"
        for fid, pkt in SONSTIGE.items()
    ]
    return "\n".join(zeilen)
