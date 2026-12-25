---
entity_id: gesamtpruefung
type: feature
created: 2026-12-25
updated: 2026-12-25
status: draft
version: "1.0"
workflow: gesamtpruefung-datev
tags: [datev, messung, werkzeug]
---

# Gesamtprüfung am DATEV-Bestand

Issue: #51 (Teil von #14). Workflow: `gesamtpruefung-datev`. Entscheidungen: ADR-0001 (echte Belege lesen), ADR-0002 (DATEV-Bestand nur Lernmaterial), ADR-0007 (einfachster Weg), ADR-0008 (Archiv nur lesen).

## Approval

- [ ] Approved

## Purpose

Alle Schritte von BuHa (Auslesen, Zuordnen, Buchungsvorschlag, Quartalspaket) laufen mit einem Aufruf hintereinander über die Belege, die das Steuerbüro schon gebucht hat, und werden mit dessen Buchungen verglichen. So ist belegt, wie gut BuHa mit dem aktuellen Stand vorschlägt und welche Fehlerursachen es gibt. Der Aufruf ist nach jeder Änderung wiederholbar.

## Ziel

- Ein Befehl auf dem Server, Laufzeit rund eine Minute, ein Bericht außerhalb des Repos.
- Je Schritt ein vorher festgelegtes Ziel und die Aussage „erreicht“, „nicht erreicht“ oder „nicht belegbar“.
- Jede Abweichung trägt eine Ursache, damit daraus Folge-Issues werden (eine Ursache je Issue).

## Nicht-Ziele

- Gefundene Fehler beheben, Regeln oder Schwellen ändern (Folge-Issues).
- Änderungen an `src/belege/`, am täglichen Lauf, an der Oberfläche oder am Archiv.
- Ein Sprachmodell: Der Vergleich ist reines Rechnen und Nachschlagen.
- Ein regelmäßiger Lauf per Cron.

## Source

- **File:** `werkzeuge/gesamt_messen.py`
- **Identifier:** `main`, `messe`, `ausgabe`

## Dependencies

| Baustein | Zweck |
|---|---|
| `werkzeuge/auslesen_messen.py` | `buchungen`, `zuordnen`, `vergleiche`, `_suchtext` |
| `werkzeuge/zuordnung_messen.py` | `bankzahlungen`, `finom_zeilen`, `wahrheit`, `sammel_wahrheit`, `_drei_schritte` |
| `werkzeuge/hinweis_messen.py` | `rechnungszeilen`, `messe` |
| `belege.kontierung` | `lies_kontoblatt`, `lerne`, `haeufige_woerter`, `schlage_vor`, `stufe` |
| `belege.buchungen` | `Speicher` in einem Wegwerfordner: `speichere`, `gebuchte` |
| `belege.datev.paket` | `posten_aus_buchungen`, `_buchungen` |
| `belege.erkennung` | `bar_bezahlt`, `privat_bezahlt` |

Keine neue Abhängigkeit.

## Scope

| Datei | Änderung |
|---|---|
| `werkzeuge/gesamt_messen.py` (neu) | Aufruf, Ablauf, Bericht, Bildschirm |
| `werkzeuge/gesamt_schritte.py` (neu) | die fünf Vergleiche samt Paketvergleich |
| `werkzeuge/gesamt_daten.py` (neu) | Datenklassen und Einlesen der Eingaben |
| `werkzeuge/zuordnung_messen.py` | `gebuchter_zeitraum` als eigene Funktion, Verhalten des bisherigen Aufrufs gleich |
| `tests/test_gesamt_messen.py` (neu) | Tests mit erfundenem Bestand |
| `docs/architektur.md` | Abschnitt zum Aufruf und zu den Zielen, ohne Messwerte |

Größe: höchstens 250 Zeilen je Datei, Funktionen höchstens 50 Zeilen. Die Grenze gilt je Datei und nicht für das ganze Vorhaben, weil es ein reines Prüfwerkzeug ist: kein App-Code, `src/belege/` bleibt unberührt (Entscheidung des Leitstands vom 2026-12-25).

## Implementation Details

**Aufruf:** `.venv/bin/python werkzeuge/gesamt_messen.py [--belege ORDNER|ZIP] [--kontoblatt CSV] [--finom CSV …] [--bericht ORDNER] [--config PFAD]`. Vorgaben: `daten/datev-2026/belege`, `daten/kontoblatt.csv` und `config.toml` vom aktuellen Ordner aus, Bericht nach `~/messungen`, Kontoauszüge alle CSV in `~/messungen/finom` (fehlt der Ordner oder ist er leer: ohne Finom).

**Belege einmal lesen:** aus Ordner oder ZIP, versteckte Dateien ausgelassen, gleiche Dateien (SHA-256) nur einmal. Das Lesen läuft in zwei Prozessen; das Ergebnis geht an alle Schritte. Die Zahl der Prozesse bleibt bei zwei, weil auf dem Server der Betrieb weiterläuft.

**Wahrheit:** Beleg ↔ Buchung wie `auslesen_messen.zuordnen`. Zu einer Rechnung gehören alle Kontoblattzeilen mit gleichem Personenkonto, gleichem Belegfeld 1 und gleichem Datum (das Steuerbüro teilt Rechnungen auf mehrere Konten auf).

**Ohne Selbsttreffer:** Je Beleg wird das Regelwerk ohne alle Zeilen seiner eigenen Rechnung gelernt, nicht nur ohne eine Zeile.

**Wie im Betrieb:** Der Vorschlag bekommt dieselben Eingaben wie `cmd_kontieren`: eigene Namen und Anschrift, häufige Wörter, Aufwandskonten nach Kontenrahmen. Entscheidungen und Regeln des Betreibers fließen nicht ein, gemessen wird der Vorschlag ohne Handarbeit; das steht im Bericht.

**Schritte und Ziele** (vor dem Gesamtdurchlauf festgelegt):

| Schritt | Gemessen an | Ziel |
|---|---|---|
| Auslesen | Belege mit Buchung: Brutto, Datum, Rechnungsnummer, Umsatzsteuer | je Angabe mindestens 95 % richtig |
| Zuordnen | Zahlungen im gebuchten Zeitraum mit bekannter Rechnung | Genauigkeit mindestens 98 % (`docs/architektur.md`) |
| Buchungsvorschlag | Vorschläge der Stufen „sicher“ und „wahrscheinlich“ | mindestens 95 % vollständig richtig (Ziel aus `buchungsvorschlaege.md`) |
| Hinweistext | Buchungstexte des Steuerbüros als Hinweis | mindestens 95 % der gedeuteten Hinweise richtig |
| Quartalspaket | Rechnungen, die ungeprüft ins Paket gingen | mindestens 95 % gebucht wie vom Steuerbüro |

Der Aussteller wird berichtet, hat aber kein Ziel: Das Kontoblatt führt Kurznamen, der Beleg Firmennamen; ob der Lieferant erkannt ist, zeigt der Buchungsvorschlag. Neben jeder Quote steht die Abdeckung (Anteil der Belege, für die es überhaupt eine Aussage gibt), damit ein Schritt sein Ziel nicht durch Schweigen erreicht: Liegt sie unter der Hälfte, heißt das Urteil „erreicht, aber nur für einen kleinen Teil der Belege“. Ist die Grundmenge leer, lautet das Urteil „nicht belegbar“.

**Zuordnen:** Der Finom-Abruf reicht nur rund 90 Tage zurück; den gebuchten Zeitraum deckt ein Finom-Export als CSV ab, der auf dem Server außerhalb des Repos liegt. Der Bericht nennt Bankzeilen des Kontoblatts ohne passende Zeile im Export als Lücke, je Monat gezählt. Ohne CSV dienen die Bankzeilen des Kontoblatts als Zahlungen: Datum, Betrag und als Gegenpartei die Kontobeschriftung, ohne Verwendungszweck. Belegfeld 1 fließt nicht in die Zahlung ein, es ist die Wahrheit. Das ist eine Näherung (die Regel über die Rechnungsnummer wird nicht geprüft); das Urteil heißt dann „nicht belegbar (Näherung: erreicht)“ bzw. „nicht belegbar (Näherung: nicht erreicht)“.

**Sonderfälle:** Barbeleg, privat bezahlt, Gutschrift, Fremdwährung, § 13b und mehrere Steuersätze werden im Buchungsvorschlag und im Paket zusätzlich je Gruppe ausgewiesen. Eine Quote als Ziel haben sie nicht (kleine Gruppen); je Gruppe steht „ohne Abweichung“, „mit Abweichung“ oder „nicht belegbar“ (kein Beleg in der Gruppe). Ein Beleg kann in mehreren Gruppen stehen.

**Privat bezahlt:** In der Gruppe stehen Belege, die BuHa selbst als privat bezahlt erkennt: Barbelege eines Lieferanten (`erkennung.bar_bezahlt`, wie `cmd_kontieren`) und Belege mit einer privaten Karte (`erkennung.privat_bezahlt`). Barbelege werden wie im Betrieb im Speicher markiert und buchen im Paket gegen das Verrechnungskonto aus `config.toml`; bucht das Steuerbüro stattdessen über den Lieferanten, ist das eine Abweichung mit der eigenen Ursache „privat bezahlt: Verrechnungskonto statt Lieferant“. Fehlt das Verrechnungskonto, zählt der Beleg als offen mit diesem Grund, weil der Betrieb dann kein Paket erzeugt. Belege mit privater Karte nimmt der Betrieb gar nicht erst an; sie zählen im Paket als offen mit dem Grund „mit privater Karte bezahlt“. Von Hand gesetzte Markierungen fließen nicht ein.

**Quartalspaket:** Die Vorschläge aller Belege mit Buchung gehen in einen `buchungen.Speicher` in einem Wegwerfordner; `gebuchte` entscheidet wie im Betrieb, was ins Paket käme und was offen bliebe. Aus den gebuchten entstehen mit `posten_aus_buchungen` und `_buchungen` die Stapelzeilen; statt des Archivs dient ein Leseobjekt im Speicher über die gelesenen Dateien. Verglichen werden je Rechnung die Zeilen als Menge: Betrag, Soll/Haben-Richtung, Personenkonto, Gegenkonto, Schlüssel (vereinheitlicht), Datum und Belegfeld 1. Fremdwährung steht wie im Betrieb mit dem EZB-Betrag des Belegtags im Paket (#140); die Kurse liest die Messung nur aus `ezb-kurse.csv` im Daten-Ordner ihrer Konfiguration, ohne nachzuladen. Ohne Kurs („Fremdwährung ohne Kurs“) oder ohne Zahlung („Fremdwährung ohne Euro-Betrag“) bleibt der Beleg offen, mit Differenz und ohne `[datev] kursdifferenzkonto` ebenfalls. Kursdifferenz-Posten werden gesondert geführt und nicht mit den Zeilen des Steuerbüros verglichen; dessen Kursdifferenzbuchung gilt als erklärt. Der Wegwerfordner wird am Ende gelöscht, auch bei Fehlern.

**Belege ohne Buchung:** werden nach Grund gezählt (nicht als Rechnung erkannt, außerhalb des gebuchten Zeitraums, übrige) und in keiner Quote verwendet; Buchungen ohne Beleg ebenso.

**Bericht:** `gesamtpruefung-<Zeitpunkt>.md` im Berichtsordner, Datei mit Rechten 600, neu angelegter Ordner mit 700. Inhalt: Programmstand (Commit), je Schritt Ziel, Quote, Abdeckung und Urteil, dann die Abweichungen gruppiert nach Ursache (Schritt, Angabe, falsch oder leer, Grund des Vorschlags) mit Dateinamen und Werten. Liegt der Berichtsordner in einem Git-Repo oder unter `daten/`, bricht der Aufruf vor dem Messen mit Ausgang 1 ab.

**Bildschirm:** nur je Schritt und Sonderfall-Gruppe das Urteil und der Pfad des Berichts, keine Zahlen, Namen oder Beträge. Diese Zeilen dürfen so ins Ticket.

**Ausgang:** 0, wenn der Durchlauf vollständig war, auch bei verfehlten Zielen; 1, wenn eine Eingabe fehlt oder ein Schritt abbricht. Unlesbare einzelne Belege zählen als „leer“ und stehen im Bericht.

## Expected Behavior

- **Input:** Belegordner oder ZIP, Kontoblatt, wahlweise Finom-CSV, `config.toml`
- **Output:** Bericht außerhalb des Repos, Urteile je Schritt auf dem Bildschirm
- **Side effects:** genau eine neue Berichtsdatei; nichts in `daten/`, im Archiv oder im Repo

## Known Limitations

- Die Wahrheit ist die Buchung des Steuerbüros; bucht es uneinheitlich, erscheint das als Abweichung und wird beim Sichten als Ursache benannt.
- Ausnahme Sammelkonto (#82, ADR-0015): Bucht das Steuerbüro eine Rechnung auf ein Personenkonto, dessen Beschriftung nach Satzzeichen mit „divers“ beginnt („Diverse Lieferanten/Kreditoren“), und schlägt BuHa ein anderes Konto vor, entfällt im Buchungsvorschlag und im Quartalspaket die Ursache „Personenkonto“; Gegenkonto, Schlüssel und die übrigen Angaben werden weiter verglichen. Bleibt nichts, ist das Urteil „Steuerbüro uneinheitlich“: eigener Abschnitt im Bericht, nicht in der Quote, aber in der Grundmenge der Abdeckung.
- Barbelege, die das Steuerbüro nicht über ein Personenkonto gebucht hat, haben keine Wahrheit und zählen als Beleg ohne Buchung.
- Häufige Wörter werden einmal aus dem vollen Regelwerk bestimmt (wie in `kontierung_messen.py`), nicht je Beleg.

## Risiken

- **Echte Daten geraten ins öffentliche Repo:** Bildschirm ohne Zahlen, Sperre für Berichtsordner im Repo, Tests nur mit erfundenen Daten.
- **Betrieb gestört:** nur lesender Zugriff, zwei Prozesse, kein Zugriff auf `buchungen.sqlite` oder `bewegungen.sqlite`.
- **Alternative (verworfen):** eine vollständige zweite Instanz mit eigenem Archiv und den echten Befehlen. Sie käme dem Betrieb näher, könnte aber Selbsttreffer nicht ausschließen, weil `belege kontieren` immer aus dem ganzen Kontoblatt lernt.

## Test Plan

- `tests/test_gesamt_messen.py` mit im Test erzeugtem Kontoblatt und erfundenen Belegen aus `tests/conftest.py`; jeder Test zuerst rot, dann grün.
- Danach die vorhandenen Tests der Messwerkzeuge und der volle Testlauf, unabhängige Testdateien gleichzeitig.
- Nachweis am echten Bestand: Gesamtdurchlauf auf dem Server, `daten/` vorher und nachher mit gleichen Prüfsummen der Eingabedateien.

## Acceptance Criteria

- **AC-1:** Given ein erfundener Belegordner und ein erfundenes Kontoblatt / When `gesamt_messen.py` einmal läuft / Then enthält der Bericht alle fünf Schritte mit Ziel, Quote, Abdeckung und Urteil, und der Ausgang ist 0, auch wenn ein Ziel verfehlt ist.
- **AC-2:** Given derselbe Bestand als Ordner und als ZIP, darin eine Datei doppelt / When beide gemessen werden / Then sind die Ergebnisse gleich, und die doppelte Datei zählt einmal.
- **AC-3:** Given ein Lieferant, dessen einzige Rechnung im Kontoblatt auf zwei Zeilen aufgeteilt ist / When der Buchungsvorschlag gemessen wird / Then ist der Lieferant für diesen Beleg unbekannt, weil keine der beiden eigenen Zeilen mitgelernt wird.
- **AC-4:** Given eine Rechnung, die genau wie vom Steuerbüro vorgeschlagen wird, und eine mit anderem Gegenkonto / When der Paketvergleich läuft / Then zählt die erste als richtig und die zweite als falsch mit der Ursache „Gegenkonto“, und eine unsichere Rechnung zählt als offen statt als falsch.
- **AC-5:** Given eine Lieferanten-Gutschrift und eine Rechnung mit zwei Steuersätzen, beide wie vom Steuerbüro gebucht / When der Paketvergleich läuft / Then stimmen Soll/Haben-Richtung und alle Teilzeilen überein, und beide stehen in ihrer Sonderfall-Gruppe.
- **AC-6:** Given keine Finom-CSV / When die Zuordnung gemessen wird / Then werden die Bankzeilen des Kontoblatts ohne Belegfeld 1 als Zahlungen verwendet, und das Urteil lautet „nicht belegbar“ mit dem Zusatz der Näherung; mit Finom-CSV lautet es „erreicht“ oder „nicht erreicht“, und Bankzeilen ohne passende Zeile im Export stehen als Lücke im Bericht.
- **AC-7:** Given ein Berichtsordner in einem Git-Repo oder unter `daten/` / When der Aufruf startet / Then endet er mit Ausgang 1 und einer Meldung, ohne zu messen und ohne eine Datei anzulegen.
- **AC-8:** Given ein erfolgreicher Lauf / When Bildschirmausgabe und Berichtsdatei geprüft werden / Then enthält der Bildschirm keine Quoten, Dateinamen, Namen oder Beträge, und die Berichtsdatei hat die Rechte 600.
- **AC-9:** Given ein Lauf mit erfundenem Bestand / When Eingabeordner und Kontoblatt vorher und nachher verglichen werden / Then sind sie unverändert, und kein Wegwerfordner bleibt übrig, auch nicht nach einem Abbruch.
- **AC-11:** Given ein Barbeleg, ein Beleg mit privater Karte, eine Rechnung in Fremdwährung ohne Zahlung und eine § 13b-Rechnung, alle beim Lieferanten gebucht / When der Paketvergleich läuft / Then bucht der Barbeleg gegen das Verrechnungskonto und zählt als Abweichung „privat bezahlt“, der Beleg mit privater Karte und die Fremdwährung zählen als offen mit ihrem Grund, die § 13b-Rechnung zählt als richtig, und jeder steht in seiner Gruppe mit deren Urteil.
- **AC-12:** Given ein Bestand, in dem weniger als die Hälfte der Belege einen Vorschlag der Stufen „sicher“ oder „wahrscheinlich“ hat und diese alle stimmen / When der Lauf endet / Then lautet das Urteil „erreicht, aber nur für einen kleinen Teil der Belege“.
- **AC-10:** Given der echte Bestand auf dem Server / When der Gesamtdurchlauf läuft / Then endet er in höchstens zwei Minuten, das Ticket #51 nennt je Schritt das Urteil ohne Zahlen, und jede Abweichungsursache hat ein eigenes Folge-Issue mit erfundenem Beispiel unter #14.

## Was darf sich nicht ändern

- `src/belege/`, Archiv, Manifest, `daten/` und der tägliche Lauf.
- Aufruf und Ausgabe der vier vorhandenen Messwerkzeuge (bestehende Tests grün).

## Definition of Done

Alle Acceptance Criteria belegt, alle Tests grün, Gesamtdurchlauf auf dem Server gemacht, Urteile im Ticket, Folge-Issues angelegt, `docs/architektur.md` aktualisiert.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue; es gelten ADR-0001, ADR-0002, ADR-0007 und ADR-0008.
- **Rationale:** Es entsteht nur ein Messwerkzeug, das nichts am Betrieb ändert und jederzeit wegfallen kann; Ziele und Wahrheit folgen früheren Specs. Eine zweite vollständige Instanz mit eigenem Archiv (verworfen, siehe Risiken) hätte eine eigene ADR gebraucht.

## Klarstellungen

- **Zuordnen:** Quote, Abdeckung und Abweichungen umfassen auch Sammel- und Teilzahlungen, sonst fehlten falsche Zuordnungen in der Genauigkeit. Ist eine Zahlung höher als die im Kontoblatt genannte Rechnung und lässt sich keine eindeutige Sammelzahlung bestimmen, zählt sie nicht mit: Die Wahrheit ist dann unbekannt.
- **Fremdwährung mit Zahlung:** Ist dem Beleg im Durchlauf eine Zahlung zugeordnet, geht wie im Betrieb der EZB-Betrag ins Paket, die Zahlung bestimmt nur die Kursdifferenz (#140); ohne Zahlung oder ohne Kurs bleibt er offen.
- **Sonderfall-Gruppe, in der alles offen ist:** Das Urteil heißt „ohne Abweichung (alle offen)“, damit es nicht nach bestätigter Richtigkeit klingt.
- **Auslesen:** Fehlt für eine der vier Angaben jeder vergleichbare Wert, lautet das Urteil „nicht belegbar“; nicht vergleichbare Belege nennt der Bericht je Angabe.
- **Hinweistext:** Ausgelassen wird wie in `hinweis_messen.py` nur die eigene Zeile; Schwesterzeilen derselben Rechnung bleiben Lernstoff. Das Ergebnis kann dadurch bei aufgeteilten Rechnungen etwas zu gut ausfallen.

## Changelog

- 2026-12-25: Erste Fassung.
- 2026-12-25: Sonderfall „privat bezahlt“ aus dem Ticket ergänzt, Urteil je Sonderfall-Gruppe, Hinweis bei geringer Abdeckung (Anmerkungen aus dem PO-Briefing).
- 2026-12-25: Werkzeug auf drei Dateien verteilt, Zeilengrenze gilt je Datei.
