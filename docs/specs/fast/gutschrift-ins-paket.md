# Mini-Spec: Gutschriften und Erstattungen als Gegenbuchung ins Quartalspaket

Issue: #4 (Teil von #13). Workflow: `gutschrift-ins-paket`, Fast Track. Nur Regeln, kein Modell (Stichwörter, Konten, Vorzeichen).

## Problem und Ziel

1. Eine Gutschrift kommt nie ins Paket, sie steht nur unter „Noch offen“ (Grund „Gutschrift“); die Vorsteuer wird nicht gemindert.
2. Eine Erstattung ohne das Wort „Gutschrift“ („Erstattung“, „Refund“, „Storno“) wird als Rechnung gelesen und würde als Aufwand gebucht.

Ziel: Gutschriften von Lieferanten gehen als Gegenbuchung ins Paket (Kreditor im Soll an Aufwand im Haben, gleiches Gegenkonto und gleicher Steuerschlüssel wie die Rechnungen des Lieferanten); Unsicheres bleibt offen mit Grund.

## Lösung

- **Erkennung (`auslesen._aus_text`):** Art „gutschrift“, wenn irgendwo im Text „Gutschrift“, „Credit note“ oder „Credit memo“ steht (wie bisher plus „Credit memo“), oder wenn in den ersten 600 Zeichen („Titelbereich“, wie `KEIN_BELEG_TITEL`) „Erstattung“, „Rückerstattung“, „Refund“ oder ein Wort mit „Storno“ steht. Der Titelbereich begrenzt Fehlalarme durch Rechnungen, die in Fußzeilen oder Bedingungen von Erstattung oder Storno sprechen.
- **Buchung (`buchungen._offen_grund`):** Eine Gutschrift ist gebucht, wenn alle Prüfungen der Rechnung bestehen (Datum, Betrag, Konten, nicht unsicher, ein Steuersatz) und das Personenkonto ein Kreditor ist. Eine Gutschrift auf ein Debitorenkonto (Kundengutschrift) bleibt offen mit Grund „Gutschrift an Kunden“. Die Zeile in `gebucht` trägt `gutschrift: True`.
- **Paket (`datev/paket.py`):** `Posten.gutschrift`; `_richtung` liefert für eine Gutschrift „Aufwand im Haben, Gegenkonto Kreditor“ (Betrag positiv, Soll/Haben-Kennzeichen kehrt sich um); Steuerschlüssel unverändert. Text und Belegnummer wie bei Rechnungen.
- **Prüfliste im Paket:** die Zeile nennt Gutschriften als „Gutschrift“.

## Scope

| Datei | Änderung |
|---|---|
| `src/belege/auslesen.py` | Regeln für Art Gutschrift |
| `src/belege/buchungen.py` | `_offen_grund`, Kennzeichen in `gebuchte` |
| `src/belege/datev/paket.py` | `Posten.gutschrift`, `_richtung`, Übernahme in `posten_aus_buchungen` |

Rund 25 Zeilen App-Code. Nicht dabei: Oberfläche (der Grund erscheint bereits in „Andere offene Belege“), Kundengutschriften als Buchung, Gutschriften mit mehreren Steuersätzen (bleiben offen), Teilzahlungen, Fremdwährung. Hinweis: #3 ändert denselben Bereich (`teile`); Gutschriften mit `teile` bleiben offen.

## Acceptance Criteria

- **AC-1:** Given erfundene Belegtexte mit „Erstattung“, „Refund“, „Credit note“, „Storno“ im Kopf / When `lies` läuft / Then Art „gutschrift“; derselbe Text mit „Erstattung“ nur nach 600 Zeichen bleibt „rechnung“.
- **AC-2:** Given eine entschiedene oder sichere Gutschrift auf einen Kreditor / When `gebuchte` läuft / Then steht sie in `gebucht` mit `gutschrift: True`.
- **AC-3:** Given dieselbe Gutschrift, aber unsicher, ohne Datum oder auf einen Debitor / Then bleibt sie offen mit dem jeweiligen Grund („unsicher“, „ohne Datum“, „Gutschrift an Kunden“).
- **AC-4:** Given eine Rechnung und eine Gutschrift desselben Lieferanten (70001, Aufwand 6805, Schlüssel 401) / When das Paket gebaut wird / Then buchen beide auf 6805 mit Schlüssel 401; Rechnung: Konto 6805 Soll, Gegenkonto 70001; Gutschrift: Konto 6805 Haben, Gegenkonto 70001, Betrag positiv.
- **AC-5:** Die Messung am eigenen Bestand (Fehlalarme der neuen Stichwörter bei Rechnungen) läuft auf dem Server; hier steht nur das Ergebnis ohne Zahlen aus dem Bestand.
