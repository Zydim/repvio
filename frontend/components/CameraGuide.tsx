type Winkel = "seite" | "schraeg_vorne" | "schraeg_hinten";

type Setup = {
  winkel: Winkel;
  /** Wo und wie das Handy steht */
  position: string;
  /** Was die Analyse unbedingt sehen muss */
  sichtbar: string;
};

const SEITE = (sichtbar: string, position = "Von der Seite · Handy auf Hüfthöhe, 2–3 m entfernt"): Setup => ({
  winkel: "seite",
  position,
  sichtbar,
});

const SETUPS: Record<string, Setup> = {
  "Bankdrücken": SEITE(
    "Stange an der Brust, Ellbogenwinkel und Gesäß auf der Bank",
    "Von der Seite · Handy auf Bankhöhe, 2–3 m entfernt – nicht vom Kopfende",
  ),
  "Schrägbankdrücken": SEITE(
    "Gewicht an der oberen Brust, Ellbogenwinkel und Gesäß auf der Bank",
    "Von der Seite · Handy auf Bankhöhe, 2–3 m entfernt – nicht vom Kopfende",
  ),
  "Dips": SEITE("Schulter und Ellbogen am tiefsten Punkt, Arme oben gestreckt"),
  "Schulterpress Kurzhantel": {
    winkel: "schraeg_vorne",
    position: "Schräg von vorne (45°) · Handy auf Brusthöhe, 2–3 m entfernt",
    sichtbar: "Beide Hanteln unten auf Schulterhöhe und oben gestreckt",
  },
  "Klimmzüge": {
    winkel: "schraeg_vorne",
    position: "Schräg von vorne (45°) · Handy auf Brusthöhe, 3–4 m entfernt – nicht von unten",
    sichtbar: "Gestreckte Arme unten und Kopf an der Stange oben",
  },
  "Chin-Ups": {
    winkel: "schraeg_vorne",
    position: "Schräg von vorne (45°) · Handy auf Brusthöhe, 3–4 m entfernt – nicht von unten",
    sichtbar: "Gestreckte Arme unten und Kopf an der Stange oben",
  },
  "Muscle-Ups": SEITE(
    "Übergang über die Stange und das Ausdrücken oben",
    "Von der Seite · Handy auf Brusthöhe, 3–4 m entfernt – nicht von unten",
  ),
  "Rudern Kabelzug": SEITE("Rücken beim Nach-vorne-Gehen und Griff am Bauch"),
  "Face Pulls Kabelturm": {
    winkel: "schraeg_hinten",
    position: "Schräg von hinten · Handy auf Schulterhöhe, 2 m entfernt",
    sichtbar: "Ellbogenhöhe und Seil am Gesicht",
  },
  "Kniebeuge": SEITE("Hüfte und Knie am tiefsten Punkt, Rücken über die ganze Bewegung"),
  "Front Squat": {
    winkel: "schraeg_vorne",
    position: "Schräg von vorne (45°) · Handy auf Hüfthöhe, 2–3 m entfernt",
    sichtbar: "Ellbogen oben und Tiefe am tiefsten Punkt",
  },
  "Zercher Squat": SEITE("Tiefe am tiefsten Punkt und Oberkörper"),
  "Kreuzheben": SEITE("Rücken und Stange nah an den Beinen – vom Boden bis oben"),
  "Rumänisches Kreuzheben": SEITE("Hüfte geht nach hinten, Rücken bleibt gerade"),
  "Hip Thrust": SEITE(
    "Hüfte oben in einer Linie mit Knie und Schulter",
    "Von der Seite · Handy auf Bankhöhe, 2–3 m entfernt – nicht auf den Boden, sonst verdeckt die Scheibe die Hüfte",
  ),
  "Bulgarian Split Squat": SEITE("Beide Knie am tiefsten Punkt"),
  "Step Up Kabelzug": SEITE("Arbeitsbein oben gestreckt und das Standbein"),
  "Ausfallschritte": SEITE("Beide Knie am tiefsten Punkt"),
  "Seitheben Kabelturm": {
    winkel: "schraeg_vorne",
    position: "Schräg von vorne (45°) · Handy auf Schulterhöhe, 2 m entfernt",
    sichtbar: "Armhöhe am höchsten Punkt",
  },
  "Hammer Curls": SEITE("Ellbogen bleiben am Körper, Arme unten gestreckt"),
};

const FALLBACK: Setup = SEITE("Der ganze Bewegungsablauf");

const WINKEL_LABEL: Record<Winkel, string> = {
  seite: "Seitlich",
  schraeg_vorne: "Schräg vorne",
  schraeg_hinten: "Schräg hinten",
};

/** Draufsicht: Athlet in der Mitte (schaut nach rechts), Handy an der passenden Stelle. */
function Skizze({ winkel }: { winkel: Winkel }) {
  // Handy-Position auf einem Kreis um den Athleten; 90° = unten (seitlich)
  const grad = { seite: 90, schraeg_vorne: 45, schraeg_hinten: 135 }[winkel];
  const r = 50;
  const cx = 62, cy = 44;
  const hx = cx + r * Math.cos((grad * Math.PI) / 180);
  const hy = cy + r * Math.sin((grad * Math.PI) / 180);
  const rot = grad + 90; // Handy zeigt zum Athleten

  return (
    <svg
      viewBox="0 0 124 120"
      className="h-28 w-28 shrink-0"
      role="img"
      aria-label={`Skizze von oben: Handy ${WINKEL_LABEL[winkel].toLowerCase()} zum Athleten`}
    >
      {/* Sichtlinie */}
      <line x1={hx} y1={hy} x2={cx} y2={cy} className="stroke-signal" strokeWidth="2" strokeDasharray="4 4" />
      {/* Athlet von oben: Schultern + Kopf, Blickrichtung nach rechts */}
      <rect x={cx - 10} y={cy - 26} width="20" height="52" rx="10" className="fill-zinc-600" />
      <circle cx={cx + 2} cy={cy} r="10" className="fill-chalk" />
      <path d={`M ${cx + 15} ${cy - 6} L ${cx + 24} ${cy} L ${cx + 15} ${cy + 6}`} className="fill-chalk" />
      <text x={cx + 28} y={cy + 4} className="fill-zinc-500" fontSize="10">vorne</text>
      {/* Handy */}
      <g transform={`translate(${hx} ${hy}) rotate(${rot})`}>
        <rect x="-11" y="-6" width="22" height="12" rx="2" className="fill-signal" />
      </g>
      <text
        x={hx}
        y={Math.min(116, hy + 20)}
        textAnchor="middle"
        className="fill-signal"
        fontSize="11"
        fontWeight="600"
      >
        Handy
      </text>
    </svg>
  );
}

export default function CameraGuide({ exercise }: { exercise: string }) {
  const setup = SETUPS[exercise] ?? FALLBACK;

  return (
    <div className="mb-5 border border-line bg-surface px-4 py-4 sm:px-5">
      <div className="flex items-start gap-4">
        <Skizze winkel={setup.winkel} />
        <div className="min-w-0">
          <p className="text-sm font-semibold text-chalk">So filmst du richtig</p>
          <p className="mt-1 text-sm text-zinc-300">{setup.position}</p>
          <p className="mt-2 text-sm text-zinc-400">
            <span className="text-zinc-300">Muss zu sehen sein:</span> {setup.sichtbar}
          </p>
        </div>
      </div>
      <ul className="mt-4 grid grid-cols-1 gap-x-6 gap-y-1.5 border-t border-line pt-3 text-sm text-zinc-400 sm:grid-cols-2">
        <li>Ganzer Körper im Bild</li>
        <li>Gutes Licht, kein Gegenlicht</li>
        <li>2–3 Wiederholungen</li>
        <li>Maximal 15 Sekunden</li>
      </ul>
      <p className="mt-3 text-xs text-zinc-500">
        Ist ein Video nicht beurteilbar, sagen wir dir warum – es zählt dann nicht für dein Kontingent.
      </p>
    </div>
  );
}
