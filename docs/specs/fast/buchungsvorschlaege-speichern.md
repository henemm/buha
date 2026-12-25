# Mini-Spec: Buchungsvorschläge im täglichen Lauf erzeugen und speichern

Issue: #96 (aufgeteilt aus #22, Epic #37). Workflow: `buchungsvorschlaege-speichern`, Fast Track. Grundlage: #21 (`kontierung.py`), #84 (`[zuordnung] ab`), Vorbereitung im Issue-Kommentar vom 23.12.2026, ADR-0012 (Sicherheitsstufe in Worten nach festen Regeln).

## Problem und Ziel

Vorschläge (Lieferant, Konto, Steuer) gibt es heute nur als Einzelbefehl; nichts wird gespeichert, BuHa (#22) und Claude (#97) haben nichts zum Prüfen. Die meisten Vorschläge sind unsicher, meist „Lieferant mehrdeutig“, weil der eigene Firmenname in jedem Beleg steht. Nach diesem Schritt erzeugt der tägliche Lauf für jeden Beleg ab dem Startdatum einen Vorschlag mit Sicherheitsstufe und Grund und speichert ihn; Entscheidungen aus der Prüfung und Regeln je Lieferant werden gespeichert, und eine Regel geht dem gelernten Vorschlag vor.

Ohne Modell, weil Lieferant → Konto eine Nachschlagetabelle ist, der Steuersatz im Beleg steht und die Stufe aus festen Gründen folgt (Regeln vor Modell).

## Scope

App-Code, zusammen rund 250 Zeilen in 5 Dateien:

| Datei | Änderung |
|---|---|
| `src/belege/kontierung.py` | eigene Namen bei der Lieferantensuche ausblenden, Grund „Beleg hat mehrere Steuersätze“, Konto-Namen aus „Beschriftung Gegenkonto“, Regel vor Historie, Sicherheitsstufe mit Grund |
| `src/belege/buchungen.py` (neu) | Speicher `daten/buchungen.sqlite`: Vorschläge schreiben, offene lesen, Auswahl, Entscheidung samt Regel speichern |
| `src/belege/cli.py` | Befehl `belege kontieren` |
| `src/belege/config.py` | `[kontierung] kontoblatt` |
| `src/belege/texte_de.py` | Steuer in Worten, Gründe und Stufen in Alltagssprache |

Dazu eine Zeile in `scripts/taeglicher-lauf.sh` und der Eintrag in `config.example.toml`. Tests (zählen nicht): `tests/test_kontierung.py`, `tests/test_buchungen.py`, `tests/test_cli.py`, alle Daten erfunden.

Nicht dabei: jede Bildschirm-Änderung und die Schnittstelle des Dienstes (#22, #101), der Weg über Claude (#97), das Aufteilen von Belegen mit mehreren Steuersätzen (#98), Übergabe ans Steuerbüro (#23), Änderungen an Archiv, Manifest, `auslesen.py`, `zuordnung.py`.

## Festlegungen

**Kontoblatt auf dem Server:** `[kontierung] kontoblatt = "daten/kontoblatt.csv"` (relativ zur `config.toml`). Die Datei liegt nur unter `daten/` (nicht im Repo), Claude legt sie einmal per scp ab. Das Regelwerk wird bei jedem Lauf frisch gelernt. Ohne Eintrag macht `kontieren` nichts und endet mit 0 („Kontierung nicht eingerichtet“); Eintrag vorhanden, Datei fehlt → Fehlermeldung, Ausgang 1 (der Lauf setzt dann keinen Erfolgsstempel).

**Eigene Namen ausblenden:** Die Namenswörter aus `[erkennung] empfaenger` (dort stehen die eigenen Namen schon, kein zweiter Eintrag) werden vor der Lieferantensuche aus Aussteller und Belegtext entfernt; sie zählen nie als Treffer. Erfolg wird an der Messung aus #21 gemessen (Ziel: „Lieferant mehrdeutig“ höchstens halb so oft wie vorher; „wahrscheinliche“ Vorschläge (gelernt ohne Gründe, in #21 „sicher“) weiter mindestens 95 % richtig). Wird das Ziel verfehlt, stehen die Zahlen im Issue und die Ursache wird mit einer weiteren Regel behoben, bevor der Schritt fertig ist.

**Mehrere Steuersätze:** Hat der Beleg mehr als einen Steuersatz außer 0 %, ist der Schlüssel `mehrere` (keine Ersatzwahl aus der Historie), Grund „Beleg hat mehrere Steuersätze“, die Sätze stehen im Vorschlag (`saetze`). Ein solcher Vorschlag ist nie sicher.

**Konto-Namen:** `lies_kontoblatt` übernimmt „Beschriftung Gegenkonto“; das Regelwerk kennt je Gegenkonto den zuletzt gebuchten Namen. Steuer in Worten über eine feste Tabelle in `texte_de.py`: 401 „19 % Vorsteuer“, 402 „7 % Vorsteuer“, 506 „EU-Ausland (Steuer schuldet der Empfänger)“, 511 „Ausland (Steuer schuldet der Empfänger)“, leer „ohne Steuer“, `mehrere` „<Sätze> Vorsteuer“ (z. B. „7 % und 19 % Vorsteuer“); unbekannter Schlüssel „Schlüssel <n>“.

**Regel vor Historie:** Gibt es für den erkannten Lieferanten eine Regel (die jüngste gilt), kommt das Konto aus der Regel; die Steuer aus dem Beleg, sonst aus der Regel. Der Vorschlag ist dann sicher, außer bei mehreren Steuersätzen.

**Sicherheitsstufe (fest, keine geschätzte Zahl):**
Wie dem Betreiber in #22 gezeigt und von ihm gewählt (Entwurf und Entscheidungskarte):
- **Sicher:** nur mit Regel des Lieferanten (außer bei mehreren Steuersätzen) → Grund „Deine Regel für diesen Lieferanten“.
- **Wahrscheinlich:** gelernter Vorschlag ohne Gründe (Lieferant bekannt, bisher immer gleich gebucht) → „Bisher {n} Belege, immer dieses Konto“.
- **Unsicher:** alles andere (neu, widersprüchlich, mehrere Steuersätze). Stufengrund nach dem ersten Grund in dieser Reihenfolge: mehrdeutig „Zwei Firmennamen im Beleg“, unbekannt „Neuer Lieferant“, mehrere Sätze „Mehrere Steuersätze“, „Lieferant nur im Belegtext gefunden“, „Bisher nur 1 Beleg von diesem Lieferanten“, „Dieser Lieferant ging auf verschiedene Konten“, „Steuer laut Beleg, bei diesem Lieferanten neu“, „Steuer wechselt bei diesem Lieferanten“. Auch eine für den Lieferanten neue Steuer bleibt unsicher: eine abweichende Steuer ist genau der Fall, den der Betreiber sehen soll.
Jeder technische Grund hat einen festen Satz in Alltagssprache in `texte_de.py` (dieselben Sätze wie oben); `gruende` liefert alle, `stufe_grund` den einen.

**Welche Belege:** alle Einträge des Index mit Art Rechnung oder Gutschrift und Belegdatum (sonst Leistungsdatum) ab `[zuordnung] ab`; ohne Startdatum keine. Ausgelesene Angaben kommen aus dem Zwischenstand `beleg_angaben` von `zuordnen` (läuft davor); das Archiv wird nur für Belege gelesen, deren Angaben oder Belegtext noch fehlen. Der Belegtext liegt als jederzeit neu erzeugbarer Zwischenstand in `buchungen.sqlite` (`beleg_text`).

**Speicher `daten/buchungen.sqlite`** (neben `bewegungen.sqlite`, Rechte 0600, WAL wie dort):
- `vorschlag` (sha256, konto, gegenkonto, schluessel, saetze, stufe, gruende, betrag in Cent, datum, rechnungsnummer, dateiname, format, zeitpunkt, programm). Offene Vorschläge (ohne Entscheidung) werden bei jedem Lauf neu berechnet und ersetzt; entschiedene bleiben unverändert.
- `entscheidung` (sha256, art `bestaetigt` oder `geaendert`, konto, gegenkonto, schluessel, zeitpunkt); nur einfügen, nie ändern oder löschen.
- `regel` (konto, gegenkonto, schluessel, zeitpunkt, sha256 des auslösenden Belegs); nur einfügen, die jüngste je Konto gilt, ältere bleiben stehen.
- `konto_name` (nummer, name, art `lieferant` oder `gegenkonto`), bei jedem Lauf aus dem Kontoblatt erneuert, damit der Dienst ohne Kontoblatt Namen zeigen kann.

**Funktionen für #22 und #97** (in `buchungen.py`, der Dienst schreibt nur über sie):
- `offene(stufe="unsicher")` → offene Vorschläge dieser Stufe ohne Entscheidung, neueste Belege zuerst, je Eintrag `sha256`, `lieferant` (Nummer, Name), `konto` (Nummer, Name), `steuer` (Schlüssel, Text), `stufe`, `stufe_grund`, `gruende`, `betrag`, `datum`, `rechnungsnummer`, `format`, `dateiname`.
- `auswahl()` → Lieferanten und Konten mit Nummer und Name, Steuer-Möglichkeiten mit Text.
- `entscheide(sha256, lieferant, konto, steuer, jetzt)` → `True`, wenn eine Regel entstand. Gleich dem Vorschlag: „bestätigt“, keine Regel; sonst „geändert“ und neue Regel für den gewählten Lieferanten. Bei `mehrere` wird die Steuer nicht entschieden und nicht in die Regel übernommen. Unbekannte Kennung → `KeyError`, schon entschieden → `ValueError`, Wert außerhalb von `auswahl()` → `ValueError`; in allen drei Fällen wird nichts gespeichert. Belegt der Lauf die Datenbank, kommt wie in #84 `sqlite3.OperationalError`.

**Befehl `belege kontieren`:** im täglichen Lauf direkt nach `zuordnen` (`timeout 15m`). Ausgabe nur Zahlen: „N Belege, S sicher, W wahrscheinlich, U unsicher, E entschieden“. Archiv liefert ein Dokument nicht → Meldung nur mit der Fehlerart, nichts gespeichert, Ausgang 1.

## Implementation Details

- **Weitere Regel nach der Messung (23.12.2026, Tech Lead, von „Festlegungen → Eigene Namen ausblenden“ vorgesehen):** Mit ausgeblendeten eigenen Namen kam „Lieferant mehrdeutig“ noch öfter vor als das Ziel. Ursache: Wörter aus Lieferantennamen, die in fast jedem Beleg stehen (etwa der Ort in der Anschrift oder allgemeine Wörter), lösten im Belegtext Gleichstände aus. Regel: Ein Namenswort, das in mehr als 20 % der Belegtexte des Laufs vorkommt, zählt nicht als Treffer (`haeufige_woerter`); unter 20 Belegtexten entfällt die Regel. Die Vorab-Messung damit erreichte das Ziel. Verworfen: Gleichstand über alle Wörter samt „GmbH“ auflösen (wählt willkürlich).
- `offene`, `auswahl`, `entscheide` sind Methoden von `buchungen.Speicher(pfad)`; `vorschlag` hat zusätzlich `stufe_grund`, `gruende` speichert die technischen Gründe als JSON.

## Acceptance Criteria

- **AC-1:** Given ein erfundenes Kontoblatt mit „Beschriftung Gegenkonto“ / When `lies_kontoblatt` und `lerne` laufen / Then kennt das Regelwerk je Gegenkonto den Namen, und die bestehenden Ergebnisse aus #21 (AC-1 bis AC-7) bleiben gleich.
- **AC-2:** Given `empfaenger = ["Beispielfirma"]`, ein Personenkonto „Beispielfirma Holding“ und ein Lieferant „Musterstrom“, und ein Beleg, in dem „Beispielfirma“ und „Musterstrom“ stehen / When `schlage_vor` läuft / Then ist „Musterstrom“ erkannt und nicht „Lieferant mehrdeutig“.
- **AC-3:** Given ein bekannter Lieferant mit immer gleichem Schlüssel und ein Beleg mit 7 % und 19 % / When `schlage_vor` läuft / Then ist der Schlüssel `mehrere` mit den Sätzen 7 und 19, Grund „Beleg hat mehrere Steuersätze“, Stufe unsicher mit „Mehrere Steuersätze“.
- **AC-4:** Given je ein Beleg für die Fälle Regel vorhanden, Regel vorhanden mit 7 % und 19 %, Lieferant mit 3 gleichen Buchungen, Steuer laut Beleg neu, neuer Lieferant, zwei Firmennamen / When die Stufe bestimmt wird / Then lauten Stufe und Grund „sicher · Deine Regel für diesen Lieferanten“, „unsicher · Mehrere Steuersätze“, „wahrscheinlich · Bisher 3 Belege, immer dieses Konto“, „unsicher · Steuer laut Beleg, bei diesem Lieferanten neu“, „unsicher · Neuer Lieferant“, „unsicher · Zwei Firmennamen im Beleg“.
- **AC-5:** Given ein erfundener Index mit drei Belegen (einer vor dem Startdatum, einer danach, eine XML-E-Rechnung danach), ein Kontoblatt und `[zuordnung] ab` / When `belege kontieren` läuft / Then stehen genau zwei Vorschläge in `buchungen.sqlite` mit Stufe, Gründen, Betrag, Datum und Format, die Ausgabe nennt nur Zahlen, Ausgang 0; ohne `[kontierung]` geschieht nichts (Ausgang 0), mit fehlender Kontoblatt-Datei Ausgang 1.
- **AC-6:** Given ein offener und ein entschiedener Vorschlag / When `kontieren` erneut läuft, nachdem sich das Kontoblatt geändert hat / Then ist der offene neu berechnet, der entschiedene unverändert; das Archiv wurde für schon bekannte Belege nicht gelesen.
- **AC-7:** Given ein offener Vorschlag / When `entscheide` mit genau seinen Werten aufgerufen wird / Then steht „bestätigt“ in `entscheidung`, keine Regel, Rückgabe `False`; ein zweiter Aufruf ergibt `ValueError` und ändert nichts.
- **AC-8:** Given zwei offene Vorschläge desselben Lieferanten / When der erste mit einem anderen Konto entschieden wird und `kontieren` danach läuft / Then steht „geändert“ samt Regel, Rückgabe `True`, und der zweite Vorschlag hat das neue Konto mit Stufe „sicher · Deine Regel für diesen Lieferanten“ (erscheint also nicht mehr unter `offene()`); vor der Entscheidung war er „unsicher“ bzw. „wahrscheinlich“, nie „sicher“.
- **AC-9:** Given eine unbekannte Kennung bzw. ein Konto außerhalb von `auswahl()` / When `entscheide` läuft / Then `KeyError` bzw. `ValueError`, und in `entscheidung` und `regel` steht nichts Neues.
- **AC-10:** Given offene Vorschläge aller drei Stufen / When `offene()` und `auswahl()` gelesen werden / Then liefert `offene()` nur die unsicheren, neueste zuerst, mit Namen für Lieferant und Konto und Steuer in Worten, ohne Pfade; `auswahl()` nennt Lieferanten, Konten und Steuer mit Text.
- **AC-11:** Given ein eigener Belegbestand / When die Messung aus #21 mit ausgeblendeten eigenen Namen läuft / Then liegt das Ergebnis (nur Zahlen, vorher und nachher, je Stufe) als Kommentar in #96, „Lieferant mehrdeutig“ kommt höchstens halb so oft vor wie vorher und mindestens 95 % der „wahrscheinlichen“ Vorschläge (gelernt ohne Gründe; „sicher“ gibt es ohne Regeln noch nicht) sind vollständig richtig.
- **AC-12:** Given der Server nach der Auslieferung / When der tägliche Lauf mit `kontieren` läuft / Then gibt es Vorschläge in `daten/buchungen.sqlite`, der Lauf ist erfolgreich (Stempel erneuert), und das Kontoblatt liegt nur unter `daten/`.

## Was darf sich nicht ändern

- Archiv, Manifest, Belegdateien, `bewegungen.sqlite` und die Zuordnung bleiben unverändert (nur gelesen); Entscheidungen und Regeln werden nie gelöscht oder überschrieben.
- `belege vorschlagen` und die Messung aus #21 funktionieren weiter; bestehende Tests grün.
- Keine echten Belegdaten, Lieferantennamen oder Kontonummern echter Lieferanten in Code, Tests, Doku oder Issue; keine neue Abhängigkeit.

## Test Plan

- Unit-Tests mit im Test erzeugtem Kontoblatt, `Angaben`-Objekten und erfundenen Belegen aus `tests/conftest.py`, lokales Archiv in `tmp_path`.
- Jeder Test zuerst rot, dann grün; danach Lauf der betroffenen Tests (`test_kontierung`, `test_kontierung_messen`, `test_buchungen`, `test_cli`, `test_zuordnung`).
- Messung am eigenen Bestand (AC-11), Lauf auf dem Server nach der Auslieferung (AC-12), beides selbst ausgeführt.

## Definition of Done

- AC-1 bis AC-12 erfüllt, alle Tests grün, Messung und Server-Lauf belegt.
- README (Befehle, `kontieren`), `docs/architektur.md` (neuer Speicher), `docs/einrichtung.md` (Kontoblatt ablegen, Lauf) und `config.example.toml` aktualisiert; Zusammenfassung im Issue geschärft; Abweichungen der Schnittstelle als Klarstellung in der Spec von #22 nachgetragen.
- Höchstens 5 Dateien App-Code, rund 250 Zeilen, Funktionen höchstens 50 Zeilen.

## Manuelle Test-Schritte

Entfallen (keine manuellen Tests); Nachweis sind die Tests, die Messung und der Server-Lauf, selbst ausgeführt.

## Inline-Test (wird während Implementierung geschrieben)

- [ ] `tests/test_kontierung.py`: AC-1 bis AC-4
- [ ] `tests/test_buchungen.py`: AC-6 bis AC-10
- [ ] `tests/test_cli.py`: AC-5
