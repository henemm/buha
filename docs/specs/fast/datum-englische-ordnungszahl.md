# Mini-Spec: Englisches Datum mit Ordnungszahl lesen (#347, Fall 1)

## Ausgangslage
Eine Zahlung blieb unter „Zahlungen ohne Beleg“, obwohl ihre Rechnung im DATEV-Bestand liegt. Die DATEV-Deckung
(`zuordnung.ordne_datev_zu`) braucht das Belegdatum; `auslesen.DATUM` las englische Angaben mit Ordnungszahl
(„30th November 2026“, „November 30th, 2026“) nicht, das Datum fehlte, die Deckung griff nicht.

## Lösung
`auslesen.DATUM` erlaubt nach der Tageszahl die Endungen st/nd/rd/th, in beiden Reihenfolgen (Tag vor Monat und
Monat vor Tag). Sonst ändert sich nichts.

## Akzeptanzkriterien
1. „30th November 2026“, „November 30th, 2026“, „1st December 2026“, „2nd …“, „3rd …“ ergeben das richtige Datum.
2. Bisher gelesene Formate ergeben unverändert dasselbe Datum (bestehende Tests grün).
3. Am Server-Bestand (lesend): ohne Korrektur 0, mit Korrektur genau 1 neue DATEV-Deckung, keine weiteren.
4. Nach Auslieferung steht die betroffene Zahlung nicht mehr unter den offenen Zahlungen.

## Nachweis
Tests `test_347_*` in `tests/test_auslesen.py`; AC 3 und 4 am Server belegt (Kommentare in #347).
Fall 2 → #350, Fall 3 → #351.
