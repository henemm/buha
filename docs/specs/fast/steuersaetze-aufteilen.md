# Mini-Spec: Belege mit mehreren Steuersätzen automatisch aufteilen

Issue: #98 (Epic #24). Workflow: `feat-98-steuersaetze`, Fast Track.

## Problem und Ziel

Ein Beleg mit 7 % und 19 % bekommt heute den Schlüssel „mehrere“, wird als unsicher zurückgehalten und fehlt im
Quartalspaket („offen: mehrere Steuersätze“). Nach diesem Schritt liest das Auslesen je Steuersatz Netto und Steuer,
der Buchungsvorschlag kennt die Teile, und der DATEV-Stapel enthält je Steuersatz eine Buchungszeile mit demselben
Beleg, Gegenkonto und Personenkonto, aber eigenem Betrag und Steuerschlüssel. Was nicht sicher erkannt wird, bleibt wie
heute zurückgehalten.

## Grundlage

- Betreiber-Entscheidung 23.12.2026 (Issue-Kommentar): nur automatisch aufteilen; Aufteilen von Hand in BuHa ist #122.
- In DATEV ist ein Split mehrere Zeilen mit gleichem Beleg und Gegenkonto, je Satz eigener BU.
- Bausteine: `auslesen._steuergruppen` (CII `ApplicableTradeTax`, UBL `TaxSubtotal`), `kontierung.schlage_vor`,
  `buchungen.Speicher.gebuchte`, `datev.paket.posten_aus_buchungen`, `_sammle_belege` (ein Beleg je SHA-256 im Zip).

## Scope

App-Code rund 90 Zeilen:

| Datei | Änderung |
|---|---|
| `src/belege/auslesen.py` | neues Feld `Angaben.teile: list[Teil(satz, netto, steuer)]`; aus E-Rechnung je Steuergruppe, aus Text-PDF nach festen Regeln |
| `src/belege/zuordnung.py` | `_aus_json` liest `teile` zurück (eine Zeile) |
| `src/belege/kontierung.py` | `Vorschlag.teile: list[(schluessel, betrag_cent)]`; Grund „mehrere Steuersätze“ nur ohne Teile; Stufe „sicher“ mit Regel auch bei Teilen |
| `src/belege/buchungen.py` | Spalte `teile` (JSON, per `ALTER TABLE` nachgerüstet, fehlt = leer); `_offen_grund` hält „mehrere“ nur ohne Teile zurück; `gebuchte` gibt die Teile mit |
| `src/belege/datev/paket.py` | `posten_aus_buchungen` macht aus einer Zeile mit Teilen je Teil einen Posten; Textliste nennt alle Schlüssel |

Tests (zählen nicht): `tests/test_auslesen.py`, `tests/test_kontierung.py`, `tests/test_buchungen.py`,
`tests/test_datev*.py`; nur erfundene Lieferanten und Beträge.

Nicht dabei: Aufteilen von Hand in BuHa (#122); Reverse Charge und Fremdwährung (Epic #24); Gutschriften (bleiben
wie heute offen); neue sichtbare Texte in BuHa (die Steuer zeigt weiter „7 % und 19 % Vorsteuer“).

## Festlegungen

**Teile aus der E-Rechnung.** Je Steuergruppe ein Teil: Satz, Netto (CII `BasisAmount`, UBL `TaxableAmount`), Steuer
(CII `CalculatedAmount`, UBL `TaxAmount`). Gruppen mit 0 % zählen mit (Schlüssel leer, „ohne Steuer“). Fehlt in einer
Gruppe Netto oder Steuer, oder ist die Summe aller `netto + steuer` nicht genau das Brutto des Belegs, bleibt `teile`
leer.

**Teile aus dem Text-PDF.** Nur für Belege mit mindestens zwei Sätzen in `steuersaetze`. Je Satz wird eine Zeile
gesucht, die „<Satz> %“ und dahinter mindestens zwei Beträge enthält; ein Betragspaar (x, s) in Leserichtung gilt als
Teil, wenn s auf den Cent `x · Satz / 100` ist (dann Netto = x) oder `x · Satz / (100 + Satz)` (dann Netto = x − s,
x ist der Bruttoteil). Ein Teil nur, wenn je Satz genau ein solches Paar gefunden wird und die Summe aller Teile
genau das Brutto ist; sonst bleibt `teile` leer. Keine Schätzung, kein Ausgleich von Rundungsdifferenzen.

**Buchungsvorschlag.** Mit mindestens zwei Teilen: Schlüssel bleibt „mehrere“, `teile` je Teil (Schlüssel 19 → 401,
7 → 402, 0 → leer; anderer Satz → keine Teile) und Bruttoteil in Cent; der Grund „Beleg hat mehrere Steuersätze“
entfällt, die Stufe ergibt sich aus den übrigen Gründen (mit Regel „sicher“, gelernt ohne Gründe „wahrscheinlich“).
Ohne Teile wie heute (Grund „mehrere Steuersätze“, unsicher). Bei Hinweis 13b keine Teile (wie heute 511).

**Entscheidung in BuHa.** Unverändert: bei „mehrere“ werden Lieferant und Konto entschieden, die Steuer nicht. Die
Teile kommen immer aus dem Vorschlag.

**Gebucht und Quartalspaket.** `gebuchte` liefert weiter eine Zeile je Beleg (Übergaben und Übersicht zählen Belege),
mit Teilen zusätzlich `teile: [{schluessel, betrag}]`. Ohne Teile gilt „mehrere“ weiter als offen („mehrere
Steuersätze“). `posten_aus_buchungen` erzeugt je Teil einen Posten: gleiches Datum, gleiche Belegnummer, gleicher Text,
gleiches Personen- und Gegenkonto, gleicher Beleg; Betrag und BU aus dem Teil. Das Beleg-Zip enthält den Beleg einmal.

**Bestand.** Vorschläge, die schon entschieden sind, behalten ihre Zeile ohne Teile (bleiben offen wie heute);
unentschiedene werden beim nächsten täglichen Lauf neu berechnet (neue Programmversion liest Angaben neu).

## Acceptance Criteria

- **AC-1:** Eine erfundene E-Rechnung (CII und UBL) mit 7 % und 19 % ergibt in `Angaben.teile` je Satz Netto und Steuer; stimmt die Summe nicht mit dem Brutto überein, ist `teile` leer.
- **AC-2:** Ein erfundenes Text-PDF mit je einer Zeile „7 % … Netto … Steuer“ und „19 % … Netto … Steuer“ (auch in der Form Bruttoteil plus Steuer) ergibt beide Teile; fehlt ein Paar oder passt die Summe nicht, ist `teile` leer.
- **AC-3:** Mit Teilen hat der Vorschlag Schlüssel „mehrere“, Teile 401 und 402 mit Bruttoteilen in Cent, keinen Grund „mehrere Steuersätze“ und mit Regel die Stufe „sicher“; ohne Teile bleibt alles wie heute (unsicher, Grund „mehrere Steuersätze“).
- **AC-4:** `gebuchte` liefert einen Beleg mit Teilen als eine gebuchte Zeile samt Teilen, auch nach einer Entscheidung in BuHa; ohne Teile bleibt er offen mit Grund „mehrere Steuersätze“.
- **AC-5:** Der DATEV-Stapel enthält für einen solchen Beleg je Teil eine Buchungszeile mit eigenem Betrag und BU, gleicher Belegnummer, gleichem Gegen- und Personenkonto; das Beleg-Zip enthält den Beleg genau einmal, die Summe der Zeilen ist das Belegbrutto.
- **AC-6:** Eine Datenbank aus dem alten Stand ohne Spalte `teile` wird ohne Fehler weiterbenutzt; ihre Vorschläge gelten als ohne Teile.

## Test Plan

- `tests/test_auslesen.py`: erfundene CII- und UBL-Rechnung mit zwei Steuergruppen (Summe passt / passt nicht); Text-PDF-Text mit Netto-und-Steuer-Zeilen, mit Bruttoteil-und-Steuer-Zeilen, mit fehlendem Paar und mit falscher Summe (AC-1, AC-2).
- `tests/test_kontierung.py`: Vorschlag mit und ohne Teile, mit Regel und gelernt, Hinweis 13b (AC-3).
- `tests/test_buchungen.py`: `gebuchte` mit Teilen, nach Entscheidung, ohne Teile; alte Datenbank ohne Spalte `teile` (AC-4, AC-6).
- `tests/test_datev*.py`: Posten je Teil, Beleg-Zip mit einem Beleg, Summe gleich Brutto (AC-5).
- Alle Tests zuerst rot, dann grün; danach betroffene Testdateien und der Quartalspaket-Ablauf lokal mit erfundenen Belegen.

## Definition of Done

- Alle AC durch Tests belegt, betroffene Tests grün.
- Ein lokaler Durchlauf mit erfundenen Belegen (E-Rechnung mit 7 % und 19 %) zeigt im erzeugten DATEV-Stapel zwei Zeilen zum selben Beleg.
- Ausgeliefert und auf dem Server aktiv; Issue #98 mit Ergebnis kommentiert und geschlossen.
