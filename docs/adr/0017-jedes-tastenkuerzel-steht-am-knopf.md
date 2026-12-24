# ADR-0017: Jedes Tastenkürzel steht am Knopf

- **Status:** gilt
- **Datum:** 2026-12-24
- **Quelle:** Issue #17
- **Entscheidung von:** Betreiber. Nur der Betreiber hebt diese ADR auf.

## Kontext

Die Blätter-Knöpfe der Prüfansicht („1 von 3“) zeigen keinen Hinweis auf ein Kürzel; die Ansicht hat noch gar keins (die Kürzel aus dem Vorgängerprojekt deckten nur die Listen ab).

## Entscheidung

Jede Ansicht mit Blättern oder wiederkehrenden Aktionen ist per Tastatur bedienbar, und jeder Knopf mit Kürzel zeigt beim Darüberfahren einen Tooltip mit dem Kürzel (z. B. „Nächste Buchung (→)“). Die Kürzel stehen auch in der Übersicht unter „?“. Umsetzung: #16.

## Wortlaut des Betreibers

„hier fehlt ein Tooltip mit dem Hinweis zum Tastatur-Shortcut“.

## Folgen

Neue Knöpfe mit Kürzel brauchen den Tooltip als Teil der Abnahme.
