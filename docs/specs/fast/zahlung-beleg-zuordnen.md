# Mini-Spec: Beleg und Zahlung automatisch zuordnen (mit Trefferquote)

Issue: #19 (Epic #36, Gesamtauftrag #25). Workflow: `zahlung-beleg-zuordnen`, Fast Track.

## Problem und Ziel

Seit #18 liegen die Finom-Kontobewegungen in `daten/bewegungen.sqlite` (Tabelle `transaktion`), seit #20 liest das Programm aus jedem Beleg Betrag, Datum, Aussteller und Rechnungsnummer (`auslesen.lies`). Beides ist noch nicht verbunden. Nach diesem Schritt ordnet das Programm jeder erledigten Zahlung den passenden Beleg aus dem Archiv zu, aber nur, wenn das Paar nach festen Regeln eindeutig ist; alles andere bleibt offen und wird nicht geraten. Die Zuordnung steht in einer eigenen Tabelle, das Archiv bleibt unberührt. Eine Messung gegen den DATEV-Bestand 2026 zeigt, wie oft eine Zuordnung stimmt und wie viele Zahlungen sie erfasst.

## Grundlage

- `docs/architektur.md`: Tabelle `zuordnung` (transaktion_id, beleg_id, betrag, n:m) ist vorgesehen; Kopfdaten gehören nicht in die unveränderbaren Metadaten.
- `bewegungen.py`: Betrag in Cent, ausgehend negativ, `datum` = Ausführung (UTC), `status` (für Belege zählt `Completed`).
- `auslesen.Angaben`: `brutto`, `waehrung`, `datum`, `leistungsdatum`, `aussteller`, `rechnungsnummer`, `art`, `quelle`.
- `kontierung.namenswoerter` (Namenswörter ohne Allerweltswörter), `erkennung.normiert` (Rechnungsnummer normiert).
- Messgrundlage, nur lokal, nie ins Repo: Kontoblatt mit Zahlungszeilen auf Personenkonten (Personenkonto an Bank); Finom-Kontoauszug als CSV (`Buchungsdatum`, `Auftraggeber/Empfänger`, `Verwendungszweck`, `Betrag` mit Vorzeichen); Beleg-ZIP.
- Messung #20: Text-PDFs liefern das Brutto deutlich seltener als E-Rechnungen (Nachschärfung in #69). Die Abdeckung der Zuordnung bei Text-PDFs wird deshalb niedrig sein; das ist erwartet und wird mit #69 besser, ohne Änderung hier.
- Der Befehl muss mit leerer oder fehlender Tabelle sauber laufen.
- ADR 0001 (echte Belege lesen), ADR 0002 (DATEV-Bestand nur Lernmaterial), ADR 0007 (einfachster Weg).

## Scope

App-Code, zusammen rund 190 Zeilen:

| Datei | Änderung |
|---|---|
| `src/belege/zuordnung.py` (neu) | Regeln (`ordne_zu`), Speicher der Zuordnung und des Auslese-Zwischenstands in `daten/bewegungen.sqlite` |
| `src/belege/cli.py` | Befehl `belege zuordnen` |
| `scripts/taeglicher-lauf.sh` | Schritt `belege zuordnen` nach `belege finom` |

Werkzeug ohne App-Logik: `werkzeuge/zuordnung_messen.py` (Messung gegen Kontoblatt, Finom-CSV und Beleg-ZIP).
Tests (zählen nicht zum Umfang): `tests/test_zuordnung.py`, `tests/test_zuordnung_messen.py`, Ergänzung `tests/test_cli.py` und `tests/test_taeglicher_lauf.py`; alle Daten erfunden und im Test erzeugt.

Nicht dabei: Anzeige in BuHa und Claude-Werkzeug (#84), Nachreichen (#85), Sammel- und Teilzahlungen (eine Zahlung für mehrere Belege oder umgekehrt bleibt offen), Fremdwährung (Beleg nicht in EUR bleibt offen), Änderungen an `auslesen.py`, `bewegungen.py`, `dienst.py`, `konnektor.py`, Archiv, Manifest.

## Festlegungen

**Regeln (`ordne_zu(transaktionen, belege, vergeben)`, rein, ohne Ein- und Ausgabe):** Eingabe sind Transaktionen (Zeilen der Tabelle `transaktion`), Belege als Paare (sha256, `Angaben`) und die schon vergebenen Kennungen. Ausgabe ist die Liste neuer Paare (finom_id, sha256, betrag in Cent, regel).
1. Es zählen nur Transaktionen mit Status `Completed` und Währung `EUR`, die noch keinen Beleg haben, und Belege mit `brutto`, Währung `EUR` und Datum (`datum`, sonst `leistungsdatum`), die noch keiner Zahlung zugeordnet sind.
2. Ein Beleg ist **Kandidat** einer Transaktion, wenn alles zutrifft:
   - **Betrag:** Brutto in Cent gleich dem Betrag der Transaktion ohne Vorzeichen, auf den Cent.
   - **Richtung:** ausgehende Zahlung nur zu `art = rechnung`; eingehende Zahlung zu `rechnung` (Ausgangsrechnung) oder `gutschrift`.
   - **Datum:** Zahltag (Tag aus `datum` der Transaktion) frühestens 7 Tage vor und spätestens 60 Tage nach dem Belegdatum.
   - **Aussteller oder Nummer:** Ein Namenswort (`kontierung.namenswoerter`, ab 4 Buchstaben, ohne Allerweltswörter) aus Gegenpartei oder Verwendungszweck steht im Aussteller (ohne Groß/Klein), oder die normierte Rechnungsnummer (mindestens 4 Zeichen) steht im normierten Verwendungszweck. Regel im Ergebnis: `nummer`, wenn die Nummer passt, sonst `name`.
3. **Eindeutig:** Ein Paar entsteht nur, wenn die Transaktion genau einen Kandidaten hat und dieser Beleg genau eine Transaktion als Kandidat hat. Alles andere bleibt offen; es wird nichts gespeichert.
4. Die Reihenfolge der Eingaben ändert das Ergebnis nicht.

**Speicher (`daten/bewegungen.sqlite`, Muster wie `bewegungen.Speicher`: WAL, Datei 600, eine Transaktion je Lauf):**
- Tabelle `zuordnung` (finom_id, sha256, betrag, regel, zeitpunkt, programm; Schlüssel finom_id + sha256). Nur Einfügen, nie Ändern oder Löschen. Ein späterer Lauf vergibt weder die Transaktion noch den Beleg ein zweites Mal.
- Tabelle `beleg_angaben` (sha256, angaben als JSON, programm): Zwischenstand von `auslesen.lies`, damit nicht jeder Lauf alle Belege aus dem Archiv lädt. Eine Zeile wird neu ausgelesen, wenn `programm` nicht zur laufenden Version passt. Der Zwischenstand ist jederzeit neu erzeugbar und kein Beleg.

**Befehl `belege zuordnen`** (braucht `config.toml`):
- Belege sind die Einträge des lokalen Index (`manifest.jsonl`); fehlt ein Eintrag im Zwischenstand, liest der Befehl das Dokument aus dem Archiv (nur lesend) und legt die Angaben ab.
- Ausgabe eine Zeile nur mit Zahlen: `N Zahlungen geprüft, K neu zugeordnet, Z insgesamt zugeordnet, O offen`. Keine Namen, Beträge oder Dateinamen.
- Ausgang 0 auch ohne Transaktionen oder Belege (leere oder fehlende Tabelle `transaktion`). Ausgang 1, wenn das Archiv ein Dokument nicht liefert; dann wird nichts gespeichert.
- Doppelte Läufe sind unschädlich: Der zweite Lauf ergibt 0 neu zugeordnet.

**Täglicher Lauf:** `timeout 15m "$BELEGE" zuordnen` direkt nach `belege finom`. Scheitert der Schritt, gibt es keinen Erfolgsstempel (wie bei den anderen Schritten).

**Messung (`werkzeuge/zuordnung_messen.py KONTOBLATT.csv FINOM.csv BELEGE.zip [--details] [--config PFAD]`):**
- Zahlungen: die Zeilen der Finom-CSV (Datum aus `Buchungsdatum`, Betrag mit Vorzeichen → Richtung, Gegenpartei, Verwendungszweck, Status `Completed`, Währung `EUR`).
- Wahrheit: Finom-Zeile ↔ Zahlungszeile im Kontoblatt (Personenkonto an Bank 18xx, Betrag auf den Cent gleich, Datum höchstens 3 Tage auseinander, eindeutig) → Rechnung desselben Personenkontos mit gleichem Belegfeld 1 → Beleg wie in `auslesen_messen` (Rechnungsnummer, sonst Lieferant und Betrag). Zahlungen ohne solche Kette zählen als „ohne Wahrheit“ und gehen nur in die Zahl der Fehlzuordnungen ein, wenn das Programm sie zuordnet.
- Ausgabe nur Zahlen: Zahlungen gesamt, mit Wahrheit; Zuordnungen richtig, falsch (anderer Beleg oder Zahlung ohne Wahrheit), offen; **Genauigkeit** = richtig / (richtig + falsch), **Abdeckung** = richtig / Zahlungen mit Wahrheit; beides auch je Quelle des Belegs (`xml`, `text`). `--details` listet Abweichungen mit Werten nur im Terminal; das geht nie ins Repo oder Issue.
- **Ziel:** Genauigkeit mindestens 98 % (eine falsche Zuordnung versteckt einen fehlenden Beleg und wiegt schwerer als eine offene Zahlung). Wird es verfehlt, werden die Regeln verschärft (engeres Datumsfenster, Nummer statt Name), bis es erreicht ist; die Zahlen jeder Fassung kommen ins Issue. Für die Abdeckung gibt es kein Ziel, sie ist die Nulllinie für #69.

## Acceptance Criteria

- **AC-1:** Given eine ausgehende erledigte Zahlung über 119,00 € an „Beispiel Software GmbH“ am 10.04.2026 und genau ein Beleg über 119,00 € vom 03.04.2026 mit Aussteller „Beispiel Software GmbH“ / When `ordne_zu` läuft / Then entsteht genau dieses Paar mit Betrag 11900 und Regel `name`.
- **AC-2:** Given zwei Belege über denselben Betrag vom selben Aussteller im Datumsfenster einer Zahlung / When `ordne_zu` läuft / Then entsteht kein Paar; ebenso bei zwei passenden Zahlungen für einen Beleg.
- **AC-3:** Given ein Beleg, der in Betrag und Datum passt, dessen Aussteller aber kein Namenswort mit Gegenpartei und Verwendungszweck teilt / When `ordne_zu` läuft / Then entsteht kein Paar; steht seine Rechnungsnummer im Verwendungszweck, entsteht das Paar mit Regel `nummer`.
- **AC-4:** Given eine Zahlung 8 Tage vor bzw. 61 Tage nach dem Belegdatum, eine Zahlung mit Status `ToPay`, ein Beleg ohne Brutto, ein Beleg in `USD` und ein Beleg mit 1 Cent Unterschied / When `ordne_zu` läuft / Then entsteht in keinem Fall ein Paar; 7 Tage davor und 60 Tage danach ergeben ein Paar.
- **AC-5:** Given eine eingehende Zahlung, die zu einer Gutschrift passt, und eine ausgehende Zahlung, die nur zu einer Gutschrift passt / When `ordne_zu` läuft / Then entsteht nur das Paar mit der eingehenden Zahlung.
- **AC-6:** Given ein Beleg oder eine Transaktion, die schon vergeben ist, und ein neuer Beleg mit gleichem Betrag / When `ordne_zu` läuft / Then werden schon vergebene weder neu vergeben noch zählen sie als Kandidat; dieselben Eingaben in umgekehrter Reihenfolge ergeben dieselben Paare.
- **AC-7:** Given ein lokales Archiv mit zwei erfundenen Belegen samt Index und eine Datenbank mit drei Transaktionen, von denen eine eindeutig passt / When `belege zuordnen` zweimal läuft / Then steht nach dem ersten Lauf genau ein Paar in `zuordnung`, die Ausgabe enthält nur Zahlen (1 neu zugeordnet), der zweite Lauf meldet 0 neu zugeordnet, und Archiv und Index sind byte-gleich wie vorher.
- **AC-8:** Given eine Datenbank ohne Tabelle `transaktion` / When `belege zuordnen` läuft / Then endet er mit 0 und meldet 0 Zahlungen geprüft; liefert das Archiv ein Dokument aus dem Index nicht, endet er mit 1 und `zuordnung` bleibt leer.
- **AC-9:** Given ein Eintrag in `beleg_angaben` mit passender Programmversion / When `belege zuordnen` läuft / Then wird das Dokument nicht aus dem Archiv gelesen; bei anderer Version wird es neu gelesen.
- **AC-10:** Given der tägliche Lauf mit einem Attrappen-Befehl / When `zuordnen` scheitert / Then wird kein Erfolgsstempel gesetzt; gelingen alle Schritte, ruft der Lauf `zuordnen` nach `finom` auf und setzt den Stempel.
- **AC-11:** Given ein erfundenes Kontoblatt, eine erfundene Finom-CSV und ein erfundenes Beleg-ZIP mit drei Zahlungen (eine richtig zuordenbar, eine mehrdeutig, eine ohne Wahrheit) / When `werkzeuge/zuordnung_messen.py` läuft / Then nennt die Ausgabe 1 richtig, 0 falsch, Genauigkeit 100 % und Abdeckung 50 %, und ohne `--details` stehen keine Namen, Beträge oder Dateinamen darin.
- **AC-12:** Given ein eigener Belegbestand / When die Messung läuft / Then liegt das Ergebnis (nur Zahlen, gesamt und je Quelle) als Kommentar im Issue #19, und die Genauigkeit ist mindestens 98 % (sonst Verschärfung wie oben, mit Zahlen im Issue).

## Was darf sich nicht ändern

- Archiv, Manifest, Metadaten und die Tabelle `transaktion` bleiben unverändert; `belege zuordnen` liest sie nur.
- `auslesen.lies`, `kontierung.schlage_vor`, `belege finom` und die bestehenden Messwerkzeuge liefern dieselben Ergebnisse (bestehende Tests grün).
- Keine echten Namen, Beträge oder Belegdaten in Code, Tests, Ausgabe oder Issue; keine neue Abhängigkeit.

## Test Plan

- Unit-Tests mit erfundenen `Angaben`-Objekten und Transaktionszeilen für die Regeln (AC-1 bis AC-6); CLI-Test mit lokalem Archiv in `tmp_path` und erfundenen Belegen aus `tests/conftest.py` (AC-7 bis AC-9); täglicher Lauf über `BELEGE_BEFEHL`-Attrappe (AC-10); Messwerkzeug mit erfundenen Dateien (AC-11).
- Jeder Test zuerst rot, dann grün; danach Lauf der betroffenen Tests (`test_zuordnung`, `test_zuordnung_messen`, `test_cli`, `test_taeglicher_lauf`, `test_auslesen`, `test_kontierung`).
- Nachweis am echten Bestand: Messung am eigenen Bestand (AC-12); `belege zuordnen` einmal gegen eine Kopie von Index und Datenbank auf dem Server (Archiv nur lesend), Ausgabe nur Zahlen.

## Definition of Done

- AC-1 bis AC-12 erfüllt, alle Tests grün, bestehende Tests unverändert grün.
- Messergebnis (nur Zahlen) als Kommentar in #19; Zusammenfassung im Issue aktualisiert.
- README (Abschnitt Befehle) nennt `belege zuordnen`; `docs/architektur.md` beschreibt Tabellen `zuordnung` und `beleg_angaben` und die Regeln; `docs/einrichtung.md` nennt den neuen Schritt im täglichen Lauf.
- Ausgeliefert auf dem Server (täglicher Lauf ruft `zuordnen` auf).
- Höchstens 3 Dateien App-Code, rund 190 Zeilen, Funktionen höchstens 50 Zeilen.

## Manuelle Test-Schritte

Entfallen (keine manuellen Tests); der Nachweis sind die Tests oben und die Messung gegen den Bestand 2026 (AC-12), selbst ausgeführt.

## Inline-Test (wird während Implementierung geschrieben)

- [ ] `tests/test_zuordnung.py`: AC-1 bis AC-6, AC-9
- [ ] `tests/test_cli.py`: AC-7, AC-8
- [ ] `tests/test_taeglicher_lauf.py`: AC-10
- [ ] `tests/test_zuordnung_messen.py`: AC-11

## Implementation Details

- **Messung, Klarstellung 23.12.2026 (Tech Lead):** „Ohne Wahrheit“ ist unbekannt, nicht falsch. Deshalb werden nur Zahlungen im gebuchten Zeitraum des Kontoblatts gemessen (frühestes bis spätestes Datum seiner Zahlungszeilen); falsch heißt „anderer Beleg als die Wahrheit“; Zuordnungen ohne Wahrheit zählen als **ungeprüft** und werden einzeln mit `--details` gesichtet. Ziel bleibt Genauigkeit mindestens 98 %; zusätzlich wird „Genauigkeit streng“ = richtig / (richtig + falsch + ungeprüft) berichtet.
- **Beträge 0 (Adversary F002, 23.12.2026):** Zahlungen und Belege mit Betrag 0 bilden nie ein Paar.
- **Beschädigter Zwischenstand (Adversary F001, 23.12.2026):** Eine nicht lesbare Zeile in `beleg_angaben` gilt als fehlend; das Dokument wird neu aus dem Archiv gelesen.
- **Umfangswächter aus #18 entfernt (Adversary F003, 23.12.2026, Tech Lead):** `test_ac13_keine_neue_abhaengigkeit_konnektor_unveraendert` verglich den Zweig gegen den Hauptstand und ließ nur die Dateien von #18 zu; er wäre bei jedem späteren Zweig rot geworden. Er war ein Prüfschritt für #18, kein dauerhafter Schutz, und ist deshalb entfernt. „Keine neue Abhängigkeit“ für #19 ist per Diff belegt (`pyproject.toml`, `konnektor.py` unverändert).
- **Gültiges JSON mit unbrauchbaren Werten im Zwischenstand (Nachprüfung, 23.12.2026, Tech Lead):** Eine lesbare Zeile in `beleg_angaben` mit z. B. `datum` 5 oder `brutto` "sNaN" führt zu einem Abbruch statt Neulesen. Nicht behoben: Der Zwischenstand wird nur vom eigenen Programm geschrieben, ein frisches Lesen derselben Werte scheiterte ebenso (keine Regression), und der tägliche Lauf meldet den Abbruch über den fehlenden Erfolgsstempel.
