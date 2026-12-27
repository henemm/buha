# Mini-Spec: Rechnungen beim Anbieter abholen, zuerst GitHub (#243)

## Ausgangslage
Zu GitHub-Abbuchungen fehlen die Belege. GitHub schickt zu jeder Abbuchung eine Mail „[GitHub] Payment Receipt for
<Konto>“ von `noreply@github.com` mit PDF-Quittung, aber nur an die Haupt-Mailadresse des GitHub-Kontos (privates Postfach).
Der tägliche Lauf liest nur das Belegpostfach. Für zwei der drei offenen Zahlungen liegt die Quittung in keinem Postfach.
Eine Schnittstelle für Quittungen bietet GitHub nicht (nur Verbrauchszahlen), der Kundenbereich bräuchte Passwort und
Zwei-Faktor-Code (Recherche mit Quellen: Kommentar in #243).

## Befund (27.12.2026, nur lesend, Werte nur in der Sitzung)
- Die echte GitHub-Quittung wird mit den Regeln des Betriebs schon richtig behandelt: Erkennung „Beleg“ (Belegmerkmal und
  Betrag), Aussteller „GitHub, Inc.“, Datum, Betrag und Währung USD werden ausgelesen; die Zahlung in EUR liegt im Kursband
  und Zeitfenster der Fremdwährungsregel (#145). Es fehlt nur der Empfang.

## Lösung
1. **Abrufweg je Anbieter** als feste Rangfolge, beschrieben in `docs/abrufwege.md` samt Anbieterliste:
   (1) Mail: Belegpostfach beim Anbieter als (zusätzlichen) Rechnungsempfänger eintragen, BuHa holt die Mail wie jeden Anhang;
   (2) Rechnung hinter einem Link in der Mail: Ladeteil aus #235;
   (3) offizielle Schnittstelle mit eigenem Zugang: kleiner Abrufteil je Anbieter, der die Datei an `kern.nimm_auf` gibt (wie
   Finom); (4) Kundenbereich mit hinterlegtem Zugang: nur, wo es keinen der Wege 1 bis 3 gibt. Jeder Weg endet in derselben
   Aufnahme (Doppelschutz über die Prüfsumme, danach Zuordnung zur Zahlung).
2. **GitHub = Weg 1:** Bei GitHub (Billing, E-Mail-Empfänger) das Belegpostfach zusätzlich eintragen, in Chrome selbst, nach
   einmaliger Anmeldung des PO. Kein Code je Anbieter.
3. **Nachholen:** Die drei fehlenden Quittungen (Okt., Nov., Dez. 2026) aus der GitHub-Zahlungshistorie laden und mit
   `belege datei` auf dem Server ins Archiv aufnehmen; Zuordnung im nächsten täglichen Lauf.
4. **Absicherung mit Tests** (erfundene Daten): eine erfundene GitHub-Quittungsmail mit PDF durchläuft den Mailweg.
5. **ADR-0033** „Abrufweg je Anbieter: Mail vor Schnittstelle vor Kundenbereich“.

## Acceptance Criteria
- **AC-1:** Given eine erfundene Mail „[GitHub] Payment Receipt for beispiel“ mit PDF-Quittung (Total in USD, Rechnungsangabe der Firma, Aussteller „GitHub, Inc.“) im Belegpostfach / When `gmail.importiere` mit den Regeln läuft / Then liegt das PDF im Archiv (Quelle gmail), nicht in der Merkliste.
- **AC-2:** Given dieselbe erfundene Quittung / When `auslesen.lies` mit den Regeln läuft / Then sind Aussteller „GitHub, Inc.“, Belegdatum, Betrag und Währung USD gesetzt, die eigene Firma ist nicht Aussteller.
- **AC-3:** Given die erfundene Quittung im Archiv und eine EUR-Abbuchung „GITHUB, INC.“ einen Tag später mit einem Betrag im Kursband / When `ordne_zu` läuft / Then entsteht das Paar Quittung–Zahlung.
- **AC-4:** Given `docs/abrufwege.md` / When man sie liest / Then nennt sie die vier Wege in Rangfolge, die gemeinsame Aufnahme und die Anbieterliste mit GitHub (Weg 1, Absender, Einrichtung); README und Architektur verweisen darauf.
- **AC-5 (nachgelagert):** Given GitHub ist eingestellt / When GitHub die nächste Quittung schickt / Then kommt sie im Belegpostfach an und der tägliche Lauf archiviert sie (Beleg per `workflow.py nachweis`; GitHub schickt monatlich am Monatsanfang).
- **AC-6 (nachgelagert):** Given die drei nachgeholten Quittungen im Archiv / When der tägliche Lauf zuordnet / Then haben die drei GitHub-Zahlungen Okt. bis Dez. 2026 ihren Beleg (Beleg auf dem Server, nur in Worten im Issue).

## Was darf sich nicht ändern
- Erkennung, Auslesen, Zuordnung und Aufnahme unverändert; Archiv nur ergänzt (ADR-0008), keine Probeläufe dagegen.
- Keine Weiterleitungsregel im privaten Postfach (abgestimmt mit #246); keine Zugangsdaten im Repo.

## Nicht dabei
- Kundenbereich-Abruf mit Passwort und Zwei-Faktor (bei GitHub nicht nötig); Claude im Dienst baut keine Abrufwege (#244);
  Ladeteil für Links (#235); fehlende Quittungen anderer Anbieter (#246).

## Test Plan
Erfundene Daten in `tests/test_gmail.py` (AC-1), `tests/test_auslesen.py` (AC-2), `tests/test_zuordnung.py` (AC-3).
Das Verhalten besteht schon; die Tests sichern den Abrufweg gegen Rückschritte (Regressionstests, nicht rot vorab).
AC-5 und AC-6 nach der Einstellung auf dem Server.

## Scope
Keine Änderung am App-Code. Neu `docs/abrufwege.md`, `docs/adr/0033-…`, Verweise in `README.md`, `docs/architektur.md`,
`docs/adr/README.md`; Tests in drei bestehenden Testdateien.

## Definition of Done
Tests grün, ausgeliefert, GitHub eingestellt, drei Quittungen im Archiv und zugeordnet (auf dem Server belegt), Kommentar
an #243 mit dem Aufbau „Abrufweg je Anbieter“, Meldung an den Leitstand.

## Klarstellungen
- **Zu Lösung 2 und AC-5 (Tech Lead, 27.12.2026):** Ein persönliches GitHub-Konto kennt keine zusätzlichen
  Rechnungsempfänger (nur Organisationen, GitHub Docs „Setting your billing email“); bei GitHub wurde nichts geändert.
  Ob die Quittungsmail per eng begrenzter Weiterleitung ins Belegpostfach kommt, liegt als Frage beim PO (Leitstand).
  AC-5 bleibt nachgelagert und wird erst nach dieser Entscheidung geprüft; `docs/abrufwege.md` nennt den offenen Punkt.
  Bis dahin gilt „Keine Weiterleitungsregel im privaten Postfach“ unverändert.
- **PO-Entscheidung zu AC-5 (27.12.2026, Kommentar in #243):** Der PO hat einer eng begrenzten Weiterleitung zugestimmt.
  Damit gilt „Keine Weiterleitungsregel im privaten Postfach“ mit einer Ausnahme: ein Filter leitet nur Mails von
  `noreply@github.com` mit „Payment Receipt“ im Betreff ans Belegpostfach weiter (Filter statt allgemeiner Weiterleitung;
  sonst nichts im privaten Postfach gelesen oder geändert). Eingerichtet am 27.12.2026, Rücknahme im Issue beschrieben.
  „GitHub ist eingestellt“ in AC-5 heißt damit: dieser Filter ist aktiv. Der Nachweis folgt mit der nächsten Quittung
  (Anfang Januar 2027) per `workflow.py nachweis`.
- **Geltung der PO-Entscheidung (Tech Lead, 27.12.2026):** Sie ändert Lösung 2 (statt Zusatzempfänger bei GitHub: der
  Filter oben) und ist die einzige Ausnahme von „Keine Weiterleitungsregel im privaten Postfach“ in „Was darf sich nicht
  ändern“.
- **ADR-Nummer (Tech Lead, 27.12.2026):** Beim Abgleich mit dem Hauptstand waren 0033 bis 0035 schon vergeben. Die in
  Lösung 5 und Scope genannte ADR-0033 heißt deshalb ADR-0036 (`docs/adr/0036-abrufweg-je-anbieter.md`).
