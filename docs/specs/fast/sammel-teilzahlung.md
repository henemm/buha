# Mini-Spec: Sammelzahlung und Teilzahlung zuordnen

Issue: #140 (Epic #24, Gesamtauftrag #25). Workflow: `sammel-teilzahlung`, Fast Track.

## Problem und Ziel

`belege zuordnen` (`zuordnung.ordne_zu`, #19) bildet nur Paare eine Zahlung ↔ ein Beleg mit gleichem Betrag. Eine Zahlung, die zwei oder mehr Rechnungen auf einmal begleicht (Sammelzahlung), und Raten auf eine Rechnung (Teilzahlung) bleiben deshalb dauerhaft unter „Zahlungen ohne Beleg“, obwohl die Belege im Archiv liegen. Danach ordnen zwei neue feste Regeln solche Zahlungen den Belegen zu, nur wenn es eindeutig ist; Mehrdeutiges bleibt wie heute offen.

## Grundlage

- Sammelzahlungen kommen vor und sind meist eindeutig; reine Betragssummen ohne weitere Bedingung treffen auch zufällig, darum die Bedingungen unten.
- Regeln vor Modell: Summen, Nummern und Namen sind deterministisch, kein Modell.
- Die Tabelle `zuordnung` (Schlüssel finom_id + sha256, Spalte `betrag` in Cent) erlaubt schon mehrere Zeilen je Zahlung und je Beleg; kein Schemawechsel. Abgestimmt mit #145: `ordne_zu` und `_regel` bleiben in Signatur und Inhalt unberührt; das Quartalspaket liest künftig den Euro-Betrag je Beleg als `SUM(betrag) GROUP BY sha256`.
- Aufteilung (Tech Lead): Die Anzeige „teilweise bezahlt“ mit Restbetrag in BuHa ist eine sichtbare Änderung mit eigenem Entwurf und wird ein eigener Schritt im Epic #24. Dieses Issue ändert nichts Sichtbares in BuHa außer, dass zugeordnete Zahlungen aus „Zahlungen ohne Beleg“ verschwinden (bestehendes Verhalten).

## Scope

App-Code rund 110 Zeilen in zwei Dateien:

| Datei | Änderung |
|---|---|
| `src/belege/zuordnung.py` | neu `ordne_sammel_zu`, `ordne_teil_zu`, Hilfsfunktion `_grund`, `Speicher.teilbetraege`; `ordne_zu`/`_regel` unverändert |
| `src/belege/cli.py` | `cmd_zuordnen` ruft nach `ordne_zu` die beiden neuen Regeln auf |

Dazu `werkzeuge/zuordnung_messen.py` (Wahrheit und Zeile für Sammelzahlungen), Doku `docs/architektur.md` (Abschnitt Zuordnung, Tabelle `zuordnung`). Tests (zählen nicht): `tests/test_zuordnung.py`, `tests/test_cli.py`, `tests/test_zuordnung_messen.py`.

Nicht dabei: Anzeige „teilweise bezahlt“, Fremdwährung (#145), Gutschriften in Sammelzahlungen, Lösen oder Ändern bestehender Zuordnungen.

## Festlegungen

**Gemeinsame Voraussetzungen (`_grund(t, a)`).** Wie `_regel`, nur ohne Betragsvergleich: Beleg der Art `rechnung`, Währung EUR, Brutto > 0, mit Datum (`datum`, sonst `leistungsdatum`); Zahltag frühestens `VOR` = 7 Tage vor, spätestens `NACH` = 60 Tage nach dem Belegdatum; Ergebnis `nummer` (normierte Rechnungsnummer ≥ 4 Zeichen im normierten Verwendungszweck), `name` (Namenswort aus Gegenpartei oder Zweck im Aussteller) oder None. Zahlungen: erledigt, EUR, Betrag ≠ 0, mit Datum, beide Richtungen.

**Reihenfolge in `cmd_zuordnen`.** Erst `ordne_zu` (1:1), dann `ordne_sammel_zu`, dann `ordne_teil_zu`; jeder Schritt bekommt als `vergeben` alle schon vergebenen finom_id und sha256 (alte Zeilen und die neuen der vorigen Schritte). Alle neuen Zeilen werden wie bisher in einer Transaktion eingefügt, nie geändert.

**Sammelzahlung (`ordne_sammel_zu(transaktionen, belege, vergeben)`).**
1. Freie Belege: nicht vergeben, erfüllen die Voraussetzungen, haben einen Aussteller, und sind für **keine** offene Zahlung ein 1:1-Kandidat nach `_regel` (sonst gehört der Fall der 1:1-Regel bzw. ist mehrdeutig).
2. Je offener Zahlung die Kandidaten: freie Belege mit `_grund` ≠ None, gruppiert nach normiertem Aussteller. Hat eine Gruppe mehr als `MAX_KANDIDATEN` = 12 Belege, bleibt die Zahlung offen. Lösung: jede Teilmenge einer Gruppe mit 2 bis `MAX_SAMMEL` = 6 Belegen, deren Brutto in Cent genau den Betrag ohne Vorzeichen ergibt.
3. Wahl je Zahlung: genau eine Lösung, in der jeder Beleg über die Nummer passt → Regel `sammel-nummer`; sonst, wenn es überhaupt genau eine Lösung gibt und keine reine Nummern-Lösung → Regel `sammel-name`; sonst bleibt die Zahlung offen.
4. Eindeutig über alle Zahlungen: Kommt ein Beleg in einer Lösung (gewählt oder nicht) einer anderen Zahlung vor, bleibt jede Zahlung, deren gewählte Lösung ihn enthält, offen.
5. Ergebnis je Beleg der Lösung eine Zeile (finom_id, sha256, Brutto des Belegs in Cent, Regel); die Summe der Zeilen einer Zahlung ist ihr Betrag.

**Teilzahlung (`ordne_teil_zu(transaktionen, belege, vergeben, teile)`).** `teile` = `Speicher.teilbetraege()`: je sha256, dessen Zeilen alle die Regel `teil` tragen, die Summe von `betrag`.
1. Offene Zahlungen ohne 1:1-Kandidaten nach `_regel` unter den freien Belegen.
2. Der Verwendungszweck nennt die normierte Nummer (≥ 4 Zeichen) von genau einem Beleg des ganzen Bestands; dieser Beleg erfüllt die Voraussetzungen mit `_grund` = `nummer`, ist nicht vergeben oder nur mit Regel `teil` vergeben, und der Betrag ohne Vorzeichen ist kleiner als sein Brutto.
3. Je Beleg: bisherige Teile plus alle neuen Kandidaten dieses Laufs ≤ Brutto → alle neuen werden zugeordnet (Regel `teil`, `betrag` = Zahlbetrag ohne Vorzeichen); sonst keiner. Ein Beleg, der über eine andere Regel vergeben ist, bekommt nie Teile.

**Ausgabe.** `cmd_zuordnen` behält Form und Wortlaut („N Zahlungen geprüft, N neu zugeordnet, N insgesamt zugeordnet, N offen“); gezählt werden wie bisher Zeilen, `offen` zählt Zahlungen ohne Zeile.

**Messung.** `werkzeuge/zuordnung_messen.py` ruft dieselben drei Schritte in derselben Reihenfolge auf. Wahrheit Sammelzahlung: Bankzeile im Kontoblatt, zu der keine einzelne Rechnung desselben Kontos mit gleicher Nummer und gleichem Betrag passt, aber genau eine Kombination aus 2 bis 6 Rechnungen desselben Kontos, datiert höchstens 90 Tage vor bis zum Zahltag, deren Summe den Betrag ergibt, und alle haben einen Beleg im ZIP → Wahrheit ist diese Menge von Belegen. Richtig heißt: zugeordnete Menge gleich Wahrheit. Neue Ausgabezeile „Sammelzahlung: Wahrheit N, richtig N, falsch N, offen N“; nur Zahlen.

## Acceptance Criteria

- **AC-1:** Given erfundene Rechnungen R-1001 (30,00 €) und R-1002 (20,00 €) desselben Ausstellers und eine Zahlung −50,00 €, deren Zweck beide Nummern nennt / When `ordne_sammel_zu` läuft / Then entstehen genau zwei Zeilen mit Regel `sammel-nummer` und Beträgen 3000 und 2000.
- **AC-2:** Given dieselben Rechnungen und eine Zahlung −50,00 € ohne Nummer, aber mit dem Namen des Ausstellers / When `ordne_sammel_zu` läuft / Then entstehen zwei Zeilen mit Regel `sammel-name`.
- **AC-3:** Given drei Rechnungen 30 €, 20 € und 20 € desselben Ausstellers und eine Zahlung −50 € nur mit Namen / When `ordne_sammel_zu` läuft / Then entsteht keine Zeile (zwei Kombinationen); nennt der Zweck die Nummern von 30 € und einer der 20-€-Rechnungen, wird genau diese Kombination zugeordnet.
- **AC-4:** Given eine Summe, die nur über Rechnungen zweier verschiedener Aussteller aufgeht, oder ein Beleg außerhalb des Fensters, oder ein Beleg, der für eine andere offene Zahlung ein 1:1-Kandidat ist, oder ein schon vergebener Beleg / When `ordne_sammel_zu` läuft / Then entsteht keine Zeile.
- **AC-5:** Given zwei Zahlungen, deren Lösungen denselben Beleg enthalten / When `ordne_sammel_zu` läuft / Then bleiben beide offen; die Reihenfolge der Eingaben ändert das Ergebnis nicht.
- **AC-6:** Given eine Gruppe mit mehr als 12 Kandidaten / When `ordne_sammel_zu` läuft / Then bleibt die Zahlung offen, ohne dass Kombinationen dieser Gruppe gerechnet werden, und der Aufruf mit 13 Kandidaten endet in unter 1 Sekunde.
- **AC-7:** Given Rechnung R-1001 (30,00 €) und zwei Zahlungen −10,00 € und −20,00 € mit „R-1001“ im Zweck / When `ordne_teil_zu` läuft / Then werden beide mit Regel `teil` und Beträgen 1000 und 2000 zugeordnet; eine weitere Zahlung −5,00 € auf R-1001 in einem späteren Lauf (Teile schon 3000) wird nicht zugeordnet.
- **AC-8:** Given Rechnung R-1001 (30,00 €) mit gespeicherter Teilzahlung 1000 / When ein späterer Lauf eine Zahlung −20,00 € mit „R-1001“ sieht / Then wird sie zugeordnet; bei −25,00 € (Summe über Brutto) nicht.
- **AC-9:** Given ein Zweck, der zwei Belegnummern nennt, oder keine, oder eine Nummer eines 1:1 oder per Sammelzahlung vergebenen Belegs, oder ein Betrag gleich oder größer als das Brutto / When `ordne_teil_zu` läuft / Then entsteht keine Zeile.
- **AC-10:** Given eine Datenbank mit erfundenen Zahlungen für 1:1, Sammel- und Teilzahlung / When `belege zuordnen` läuft / Then stehen alle erwarteten Zeilen in `zuordnung`, `lies_offene_zahlungen` listet keine dieser Zahlungen mehr, ein zweiter Lauf fügt nichts hinzu, und bestehende Zeilen sind unverändert.
- **AC-11:** Given der erfundene Messbestand mit einer Sammelzahlung aus zwei Rechnungen / When `werkzeuge/zuordnung_messen.py` läuft / Then zeigt die Zeile „Sammelzahlung:“ Wahrheit 1 und richtig 1, die Ausgabe enthält keine Namen, Nummern oder Beträge, und die bisherigen Zeilen behalten ihre Form.

## Was darf sich nicht ändern

- `ordne_zu` und `_regel` liefern dieselben Paare wie bisher; ihre Tests bleiben grün.
- `zuordnung` wird nur ergänzt, nie geändert oder gelöscht; Archiv, Index und `transaktion` nur gelesen.
- „Kein Beleg nötig“, Nachreichen und das Quartalspaket verhalten sich wie bisher.
- Die Ausgabe von `belege zuordnen` enthält weiter nur Zahlen.

## Manuelle Test-Schritte

Keine; alles prüfen Unit-Tests mit erfundenen Daten und die Messung am eigenen Bestand (Ergebnis bleibt auf dem Server).

## Test Plan

Inline, jeweils zuerst rot, dann grün:

- [ ] `test_zuordnung.py`: Sammelzahlung AC-1 bis AC-6
- [ ] `test_zuordnung.py`: Teilzahlung und `teilbetraege` AC-7 bis AC-9
- [ ] `test_cli.py`: `belege zuordnen` mit allen drei Fällen, zweiter Lauf, offene Zahlungen (AC-10)
- [ ] `test_zuordnung_messen.py`: Zeile Sammelzahlung (AC-11)
- [ ] bestehende Tests zu `ordne_zu`, Nachreichen, „Kein Beleg nötig“, Übergaben grün

## Definition of Done

- Alle AC durch Tests belegt, alle Tests und CI grün.
- Messung am eigenen Bestand mit Nulllinie vorher (Ergebnis bleibt auf dem Server).
- Durchlauf: `belege zuordnen` gegen eine Wegwerf-Kopie mit erfundenen Daten, danach im lokal gestarteten Dienst geprüft, dass die Zahlungen unter „Zahlungen ohne Beleg“ fehlen.
- Doku `docs/architektur.md` aktualisiert; Folge-Issue „teilweise bezahlt“ im Epic #24 angelegt.

## Implementation Details

Klarstellungen des Tech Lead, 24.12.2026, nach der Gegenprüfung (Befunde F001, F002).

- **Aussteller ohne Wortzeichen (F001).** Ein Beleg, dessen Aussteller normiert leer ist (z. B. „&&“ oder „--“), gilt für Sammelzahlungen als Beleg ohne Aussteller und ist nicht frei. Sonst landen verschiedene solche Aussteller in einer Gruppe, entgegen AC-4.
- **Teilzahlung in beide Richtungen (F002).** Teilzahlungen gelten wie alle Zahlungen in beide Richtungen: Abbuchung als Rate auf eine Eingangsrechnung, Gutschrift als Kundenrate auf eine Ausgangsrechnung. Keine Änderung am Code.
- **Wahrheit der Messung schärfer.** Fremdwährungskäufe (Betrag plus Gebühr als zwei Buchungszeilen) und Rechnung plus Quittung desselben Kaufs sehen in der Buchhaltung wie Sammelzahlungen aus. Eine Kombination zählt deshalb nur als Sammelzahlungs-Wahrheit, wenn ihre Rechnungen paarweise verschiedene Rechnungsnummern haben und alle zugehörigen Belege in EUR sind; sonst ist die Bankzeile keine Sammelzahlung und zählt nicht zur Wahrheit.
