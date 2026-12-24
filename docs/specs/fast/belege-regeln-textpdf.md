# Belege auslesen: Regeln für Text-PDFs nachschärfen (#69)

Teil von Epic #36, folgt auf #20 (Regel-Nulllinie). Ändert nur `src/belege/auslesen.py` (Regeln für `quelle = "text"`) und dessen Tests; E-Rechnung, Archiv, `dienst.py`, `konnektor.py`, `erkennung.py` bleiben unberührt.

## Ziel

Bei PDFs mit Text sollen Brutto, Datum, Rechnungsnummer und Umsatzsteuer deutlich öfter stimmen. Nulllinie sind die Ausgangswerte aus #20 (Text-PDFs).

## Festlegungen

- **Summe:** „Summe (brutto)“, „Summe“ ohne Zusatz und „Gesamtsumme“ gelten als Summenwort. Stehen in der Summenzeile mehrere Beträge, ist der letzte das Brutto.
- **Netto:** „Teilsumme“ zählt als Netto-Wort. **Steuer:** „Steuern“ und „Gesamtsumme Steuern“ zählen als Steuer-Wort.
- **Plausibilität Brutto:** Gibt es mehrere Summenbeträge (z. B. Spaltenkopf „Gesamt“ vor einer Steuertabelle), gilt der größte als Brutto, nicht der erste (Netto).
- **Datum:** Format `JJJJ/MM/TT` wird erkannt (ISO-Ausgabe), ungültige Daten bleiben ohne Treffer.
- **Rechnungsnummer:** weitere Schlüsselwörter (z. B. „Rechnungs-Nummer“, „Rechnung Nr“, „Belegnummer“, „Invoice no“, „Invoice number“); ein Treffer muss eine Ziffer enthalten und darf kein reines Wort sein (kein Treffer auf „Bezahlmethode“).
- **Steuersatz:** Steht der Satz nicht neben dem Schlüsselwort (Tabellenzeile unter „Steuern (%)“), gelten 19 %, 7 % und 0 % in beliebigen Zeilen als Satz; Zeilen mit Rabatt, Skonto oder discount zählen nicht.
- Keine echten Belegdaten in Code, Tests, Doku oder Issues; Tests nutzen erfundene Belegtexte.

## Acceptance Criteria

- **AC-1:** Ein erfundener Beleg mit „Summe (brutto)“ und mehreren Beträgen in der Summenzeile liefert als Brutto den letzten Betrag der Zeile.
- **AC-2:** Ein erfundener Beleg mit „Teilsumme“, „Gesamtsumme Steuern“ und „Summe“ ohne Zusatz liefert Netto, Steuer und Brutto richtig.
- **AC-3:** Ein erfundener Beleg mit Spaltenkopf „Gesamt“ vor einer Steuertabelle liefert das größte Summenbetrag-Brutto, nicht das Netto.
- **AC-4:** Ein Datum im Format `2026/03/15` wird als `2026-03-15` erkannt; `2026/13/45` ergibt kein Datum.
- **AC-5:** Neue Schlüsselwörter für die Rechnungsnummer werden erkannt; „Bezahlmethode“ und ähnliche Wörter ohne Ziffer ergeben keine Rechnungsnummer.
- **AC-6:** Die bisherigen Tests in `tests/test_auslesen.py` bleiben grün (keine Verschlechterung für E-Rechnungen und bisherige Layouts).
- **AC-8:** Ein erfundener Beleg mit „19 %“ in einer Tabellenzeile unter „Steuern (%)“ liefert den Satz 19; eine Zeile „19 % Rabatt“ liefert keinen Satz.
- **AC-7:** Nach der Änderung wird am eigenen Bestand neu gemessen; die Quoten je Angabe stehen mit Vergleich zur Nulllinie als Zahlen im Issue #69 und liegen bei Brutto, Datum, Rechnungsnummer und Umsatzsteuer jeweils über der Nulllinie.

## Scope

Eine Code-Datei (`src/belege/auslesen.py`) Tests in `tests/test_auslesen.py`. Gut 50 Zeilen App-Code, keine neuen Abhängigkeiten, keine neuen Berechtigungen oder Speicherschlüssel.

## Definition of Done

Alle Acceptance Criteria erfüllt, Build und alle Tests grün, Neumessung als Zahlen im Issue #69, README/Doku-Stand der Auslesequoten aktualisiert.

## Test Plan

Zuerst rote Unit-Tests je Muster mit erfundenen Belegtexten (AC-1 bis AC-5), dann Regeln anpassen bis grün; danach `.venv/bin/pytest` komplett (AC-6); danach Messlauf mit `werkzeuge/auslesen_messen.py` am eigenen Bestand (AC-7). Keine UI-Änderung, daher kein UI-Test.
