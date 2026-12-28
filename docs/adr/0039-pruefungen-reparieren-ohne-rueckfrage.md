# ADR-0039: Reparaturen an den eigenen Prüfungen starten ohne Rückfrage

- **Status:** gilt
- **Datum:** 2026-12-28
- **Quelle:** Issue #307 (wackelnder Oberflächentest)
- **Entscheidung von:** Betreiber (28.12.2026). Nur der Betreiber hebt diese ADR auf.

## Kontext

Wackelnde oder zeitabhängige Tests und die Prüftechnik selbst bremsen jede Auslieferung, sobald sie in CI zufällig rot werden. Sie ändern nichts, was der Betreiber in BuHa sieht.

## Entscheidung

Reparaturen an den eigenen Prüfungen (wackelnde oder zeitabhängige Tests, Prüftechnik) startet der Leitstand ohne Rückfrage, sobald ein Platz frei ist. Alles in BuHa Sichtbare fragt weiter den Betreiber.

## Wortlaut des Betreibers

„Reparaturen an den eigenen Prüfungen (wackelnde oder zeitabhängige Tests, Prüftechnik) startet der Leitstand ohne Rückfrage, sobald ein Platz frei ist; alles in BuHa Sichtbare fragt weiter den PO.“ (28.12.2026, Kommentar an #307)

## Alternative

- **Jede Prüfungs-Reparatur vorher beim Betreiber bestätigen lassen:** verworfen, weil sie nichts Sichtbares ändert und nur Zeit kostet.

## Folgen

- Ein Test wird dabei nie gelockert, um grün zu werden; die Reparatur beseitigt die Ursache des Wackelns.
