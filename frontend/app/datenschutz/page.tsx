import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import type { Metadata } from "next";

export const metadata: Metadata = { title: "Datenschutz" };

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section>
      <h2 className="text-base font-semibold text-zinc-200 mb-2">{title}</h2>
      {children}
    </section>
  );
}

function Ext({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <a href={href} target="_blank" rel="noopener noreferrer" className="text-signal-soft hover:text-white transition-colors">
      {children}
    </a>
  );
}

export default function DatenschutzPage() {
  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100 flex flex-col">
      <Navbar />

      <div className="max-w-3xl mx-auto px-4 md:px-6 py-10 flex-1 w-full">
        <h1 className="text-2xl font-bold mb-2">Datenschutzerklärung</h1>
        <p className="text-zinc-500 text-sm mb-10">Stand: November 2026</p>

        <div className="space-y-8 text-zinc-400 text-sm leading-relaxed">
          <Section title="1. Datenschutz auf einen Blick">
            <p>
              Die folgenden Hinweise geben einen Überblick darüber, was mit Ihren personenbezogenen
              Daten passiert, wenn Sie Repvio nutzen. Personenbezogene Daten sind alle Daten,
              mit denen Sie persönlich identifiziert werden können.
            </p>
          </Section>

          <Section title="2. Verantwortliche Stelle">
            <p>
              Ziyad Issa Mohaman<br />
              Hinter der Platte 2<br />
              35463 Fernwald<br />
              E-Mail: repvio.app@gmail.com
            </p>
          </Section>

          <Section title="3. Welche Daten wir verarbeiten und wofür">
            <ul className="list-disc list-inside mt-2 space-y-1 text-zinc-500">
              <li>E-Mail-Adresse und Passwort (verschlüsselt gespeichert) — für Ihr Benutzerkonto</li>
              <li>Bei Anmeldung mit Google: E-Mail-Adresse und Name aus Ihrem Google-Konto (der Name wird nicht gespeichert)</li>
              <li>Hochgeladene Videos — für die KI-Technikanalyse</li>
              <li>Analyse-Ergebnisse, Scores und Trainingshistorie — damit Sie Ihren Fortschritt sehen</li>
              <li>Ihre Bewertungen und Feedback zu Analysen — zur Verbesserung der Analyse</li>
              <li>Abo-Status und Stripe-Kunden-ID — zur Verwaltung Ihres Abonnements</li>
              <li>IP-Adresse — zum Schutz vor Missbrauch des kostenlosen Plans</li>
            </ul>
            <p className="mt-2">
              Rechtsgrundlage ist die Erfüllung des Nutzungsvertrags (Art. 6 Abs. 1 lit. b DSGVO);
              für den Missbrauchsschutz unser berechtigtes Interesse (Art. 6 Abs. 1 lit. f DSGVO).
            </p>
          </Section>

          <Section title="4. Hosting und Server">
            <p>
              <strong className="text-zinc-300">Website:</strong> Die Website wird bei Vercel Inc. (USA) gehostet.
              Vercel verarbeitet dabei technisch notwendige Daten wie Ihre IP-Adresse.
            </p>
            <p className="mt-2">
              <strong className="text-zinc-300">Server und Datenbank:</strong> Unser Backend und die Datenbank
              laufen bei Railway Corporation (USA) auf Servern in der EU.
            </p>
            <p className="mt-2">
              Beide Anbieter verarbeiten Daten in unserem Auftrag (Art. 28 DSGVO).
            </p>
          </Section>

          <Section title="5. KI-Videoanalyse (Anthropic Claude)">
            <p>
              Ihr Video wird nur kurz auf unserem Server zwischengespeichert. Wir entnehmen daraus einige
              Einzelbilder und übermitteln diese an die KI-Schnittstelle von Anthropic PBC (USA).
              Direkt nach der Analyse wird das Video von unserem Server gelöscht. Gespeichert bleibt
              nur das Analyse-Ergebnis.
            </p>
            <p className="mt-2">
              Anthropic verarbeitet die Bilder zur Erstellung der Analyse und speichert Schnittstellen-Daten
              nur befristet gemäß den eigenen Richtlinien. Die Daten werden nicht zum Training von KI-Modellen genutzt.
              Weitere Informationen: <Ext href="https://www.anthropic.com/legal/privacy">anthropic.com/legal/privacy</Ext>
            </p>
            <p className="mt-2">Rechtsgrundlage: Art. 6 Abs. 1 lit. b DSGVO (Vertragserfüllung).</p>
          </Section>

          <Section title="6. Anmeldung mit Google">
            <p>
              Wenn Sie sich mit Google anmelden, werden Sie zu Google weitergeleitet (Google Ireland Limited,
              Irland; Google LLC, USA). Google übermittelt uns Ihre E-Mail-Adresse und Ihren Namen.
              Die Nutzung ist freiwillig — Sie können sich alternativ mit E-Mail und Passwort registrieren,
              sofern die Registrierung geöffnet ist.
            </p>
            <p className="mt-2">
              Weitere Informationen: <Ext href="https://policies.google.com/privacy">policies.google.com/privacy</Ext>
            </p>
          </Section>

          <Section title="7. E-Mail-Versand (Resend)">
            <p>
              Für E-Mails zur Kontobestätigung und zum Zurücksetzen des Passworts nutzen wir den Dienst
              Resend (Plus Five Five, Inc., USA) mit Versand über Server in der EU. Dabei werden Ihre
              E-Mail-Adresse und der Inhalt der E-Mail verarbeitet.
            </p>
            <p className="mt-2">
              Weitere Informationen: <Ext href="https://resend.com/legal/privacy-policy">resend.com/legal/privacy-policy</Ext>
            </p>
          </Section>

          <Section title="8. Zahlungsabwicklung (Stripe, PayPal)">
            <p>
              Zahlungen werden über Stripe Payments Europe, Ltd. (Irland) abgewickelt. Stripe verarbeitet Ihre
              Zahlungsdaten auf eigenen Servern; wir erhalten keine vollständigen Karten- oder Kontodaten.
              Wenn Sie PayPal wählen, werden Ihre Zahlungsdaten zusätzlich an PayPal (Europe) S.à r.l. et Cie, S.C.A.
              (Luxemburg) übermittelt. Bei Klarna, Apple Pay oder Google Pay gilt Entsprechendes für den jeweiligen Anbieter.
            </p>
            <p className="mt-2">
              Weitere Informationen: <Ext href="https://stripe.com/de/privacy">stripe.com/de/privacy</Ext>
              {" · "}
              <Ext href="https://www.paypal.com/de/legalhub/privacy-full">paypal.com/de/legalhub/privacy-full</Ext>
            </p>
            <p className="mt-2">Rechtsgrundlage: Art. 6 Abs. 1 lit. b DSGVO (Vertragserfüllung).</p>
          </Section>

          <Section title="9. Übermittlung in die USA">
            <p>
              Einige der genannten Dienstleister haben ihren Sitz in den USA oder können Daten dorthin übermitteln.
              Die Übermittlung erfolgt auf Grundlage des EU-US Data Privacy Framework, soweit der Anbieter zertifiziert ist,
              oder auf Grundlage der EU-Standardvertragsklauseln (Art. 46 Abs. 2 lit. c DSGVO).
            </p>
          </Section>

          <Section title="10. Cookies">
            <p>
              Wir verwenden ausschließlich technisch notwendige Cookies für die Anmeldung (Login-Sitzung).
              Diese sind für den Betrieb erforderlich. Wir setzen keine Tracking- oder Werbe-Cookies ein.
            </p>
          </Section>

          <Section title="11. Speicherdauer">
            <p>
              Ihre Kontodaten, Analysen und Ihre Trainingshistorie speichern wir, solange Ihr Konto besteht.
              Hochgeladene Videos werden direkt nach der Analyse gelöscht. Wenn Sie Ihr Konto löschen,
              werden alle zugehörigen Daten gelöscht, soweit keine gesetzlichen Aufbewahrungspflichten
              (z. B. für Rechnungsdaten nach Handels- und Steuerrecht) entgegenstehen.
            </p>
          </Section>

          <Section title="12. Ihre Rechte">
            <p>Sie haben jederzeit das Recht auf:</p>
            <ul className="list-disc list-inside mt-2 space-y-1 text-zinc-500">
              <li>Auskunft über Ihre gespeicherten Daten (Art. 15 DSGVO)</li>
              <li>Berichtigung unrichtiger Daten (Art. 16 DSGVO)</li>
              <li>Löschung Ihrer Daten (Art. 17 DSGVO)</li>
              <li>Einschränkung der Verarbeitung (Art. 18 DSGVO)</li>
              <li>Datenübertragbarkeit (Art. 20 DSGVO)</li>
              <li>Widerspruch gegen die Verarbeitung (Art. 21 DSGVO)</li>
            </ul>
            <p className="mt-2">Zur Ausübung Ihrer Rechte wenden Sie sich an: repvio.app@gmail.com</p>
            <p className="mt-2">
              Sie haben außerdem das Recht, sich bei einer Datenschutz-Aufsichtsbehörde zu beschweren.
              Zuständig für uns ist der Hessische Beauftragte für Datenschutz und Informationsfreiheit,
              Gustav-Stresemann-Ring 1, 65189 Wiesbaden.
            </p>
          </Section>

          <Section title="13. Konto löschen">
            <p>
              Sie können Ihr Konto jederzeit selbst auf der Seite „Account“ löschen. Dabei werden Ihr Konto,
              Ihre Analysen und Ihre Trainingshistorie dauerhaft entfernt. Ein laufendes Abo wird dabei automatisch sofort beendet.
              Alternativ können Sie uns unter repvio.app@gmail.com kontaktieren.
            </p>
          </Section>

          <Section title="14. Änderungen">
            <p>
              Wir behalten uns vor, diese Datenschutzerklärung anzupassen. Die aktuelle Version finden Sie stets auf dieser Seite.
            </p>
          </Section>
        </div>
      </div>

      <Footer />
    </div>
  );
}
