# Adversary Dialog — gesamtpruefung-datev
Spec: docs/specs/datev/gesamtpruefung.md
Datum: 2026-12-25 08:20

## Checkliste
- [ ] **Input:** Belegordner oder ZIP, Kontoblatt, wahlweise Finom-CSV, `config.toml`
- [ ] **Output:** Bericht außerhalb des Repos, Urteile je Schritt auf dem Bildschirm
- [ ] **Side effects:** genau eine neue Berichtsdatei; nichts in `daten/`, im Archiv oder im Repo
- [ ] **AC-1:** Given ein erfundener Belegordner und ein erfundenes Kontoblatt / When `gesamt_messen.py` einmal läuft / Then enthält der Bericht alle fünf Schritte mit Ziel, Quote, Abdeckung und Urteil, und der Ausgang ist 0, auch wenn ein Ziel verfehlt ist.
- [ ] **AC-2:** Given derselbe Bestand als Ordner und als ZIP, darin eine Datei doppelt / When beide gemessen werden / Then sind die Ergebnisse gleich, und die doppelte Datei zählt einmal.
- [ ] **AC-3:** Given ein Lieferant, dessen einzige Rechnung im Kontoblatt auf zwei Zeilen aufgeteilt ist / When der Buchungsvorschlag gemessen wird / Then ist der Lieferant für diesen Beleg unbekannt, weil keine der beiden eigenen Zeilen mitgelernt wird.
- [ ] **AC-4:** Given eine Rechnung, die genau wie vom Steuerbüro vorgeschlagen wird, und eine mit anderem Gegenkonto / When der Paketvergleich läuft / Then zählt die erste als richtig und die zweite als falsch mit der Ursache „Gegenkonto“, und eine unsichere Rechnung zählt als offen statt als falsch.
- [ ] **AC-5:** Given eine Lieferanten-Gutschrift und eine Rechnung mit zwei Steuersätzen, beide wie vom Steuerbüro gebucht / When der Paketvergleich läuft / Then stimmen Soll/Haben-Richtung und alle Teilzeilen überein, und beide stehen in ihrer Sonderfall-Gruppe.
- [ ] **AC-6:** Given keine Finom-CSV / When die Zuordnung gemessen wird / Then werden die Bankzeilen des Kontoblatts ohne Belegfeld 1 als Zahlungen verwendet, und das Urteil lautet „nicht belegbar“ mit dem Zusatz der Näherung; mit Finom-CSV lautet es „erreicht“ oder „nicht erreicht“, und Bankzeilen ohne passende Zeile im Export stehen als Lücke im Bericht.
- [ ] **AC-7:** Given ein Berichtsordner in einem Git-Repo oder unter `daten/` / When der Aufruf startet / Then endet er mit Ausgang 1 und einer Meldung, ohne zu messen und ohne eine Datei anzulegen.
- [ ] **AC-8:** Given ein erfolgreicher Lauf / When Bildschirmausgabe und Berichtsdatei geprüft werden / Then enthält der Bildschirm keine Quoten, Dateinamen, Namen oder Beträge, und die Berichtsdatei hat die Rechte 600.
- [ ] **AC-9:** Given ein Lauf mit erfundenem Bestand / When Eingabeordner und Kontoblatt vorher und nachher verglichen werden / Then sind sie unverändert, und kein Wegwerfordner bleibt übrig, auch nicht nach einem Abbruch.
- [ ] **AC-11:** Given ein Barbeleg, ein Beleg mit privater Karte, eine Rechnung in Fremdwährung ohne Zahlung und eine § 13b-Rechnung, alle beim Lieferanten gebucht / When der Paketvergleich läuft / Then bucht der Barbeleg gegen das Verrechnungskonto und zählt als Abweichung „privat bezahlt“, der Beleg mit privater Karte und die Fremdwährung zählen als offen mit ihrem Grund, die § 13b-Rechnung zählt als richtig, und jeder steht in seiner Gruppe mit deren Urteil.
- [ ] **AC-12:** Given ein Bestand, in dem weniger als die Hälfte der Belege einen Vorschlag der Stufen „sicher“ oder „wahrscheinlich“ hat und diese alle stimmen / When der Lauf endet / Then lautet das Urteil „erreicht, aber nur für einen kleinen Teil der Belege“.
- [ ] **AC-10:** Given der echte Bestand auf dem Server / When der Gesamtdurchlauf läuft / Then endet er in höchstens zwei Minuten, das Ticket #51 nennt je Schritt das Urteil ohne Zahlen, und jede Abweichungsursache hat ein eigenes Folge-Issue mit erfundenem Beispiel unter #14.

## Dialog

### Runde 1
**Adversary:**
**Implementierer:**

### Runde 2
**Adversary:**
**Implementierer:**

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict
