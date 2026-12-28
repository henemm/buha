# Mini-Spec: Englisches Datum mit Ordnungszahl lesen (#347, Fall 1)

## Ausgangslage
Eine Zahlung blieb unter „Zahlungen ohne Beleg“, obwohl ihre Rechnung im DATEV-Bestand liegt. Die DATEV-Deckung
(`zuordnung.ordne_datev_zu`) braucht das Belegdatum; `auslesen.DATUM` las englische Angaben mit Ordnungszahl
(„30th November 2026“, „November 30th, 2026“) nicht, das Datum fehlte, die Deckung griff nicht.

## Scope
`auslesen.DATUM` erlaubt nach der Tageszahl die Endungen st/nd/rd/th, in beiden Reihenfolgen (Tag vor Monat und
Monat vor Tag). Sonst ändert sich nichts. Nicht hier: Bestätigungsmails ohne Rechnungswort (#350),
Regel nach Stichwort im Verwendungszweck (#351).

## Acceptance Criteria
- **AC-1:** Given ein Beleg mit „30th November 2026“, „November 30th, 2026“, „1st December 2026“, „2nd …“ oder „3rd …“ / When `auslesen` ihn liest / Then ergibt sich das richtige Datum.
- **AC-2:** Given bisher gelesene Datumsformate / When `auslesen` sie liest / Then ergibt sich unverändert dasselbe Datum.
- **AC-3:** Given der Server-Bestand (nur lesend) / When die DATEV-Deckung ohne und mit Korrektur berechnet wird / Then kommt mit Korrektur genau eine Deckung hinzu, sonst keine.
- **AC-4:** Given die Korrektur ist ausgeliefert / When `belege zuordnen` läuft / Then steht die betroffene Zahlung nicht mehr unter den offenen Zahlungen.

## Test Plan
AC-1, AC-2: Tests `test_347_*` und bestehende Tests in `tests/test_auslesen.py`, `tests/test_zuordnung.py`.
AC-3, AC-4: am Server belegt (Kommentare in #347).

## Definition of Done
Tests grün, Prüfungen grün, ausgeliefert, AC-3 und AC-4 am Server belegt.
