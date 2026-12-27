---
spec_file: docs/specs/fast/firmenpostfach-aufgaben.md
spec_sha256: ec86d3a685c92e82c209b676f81b085fb62f841cf07c8cbfceb33a84b5e2343c
spec_frozen_sha256: d12fd668589bd17ef619854975b3fbbf518c84e53110959183ce5c90254b5d97
---

# PO-Briefing: issue-260-firmenpostfach-aufgaben

- **Spec:** docs/specs/fast/firmenpostfach-aufgaben.md
- **Issue:** #260
- **Erstellt:** 2026-12-27

## Was gebaut wird

Unklare Anhänge aus dem Firmenpostfach lassen sich unter Aufgaben ansehen und archivieren wie die aus Gmail.

## Sichtbare Änderung

- **Heute:** Anhänge aus dem Firmenpostfach lassen sich unter Aufgaben weder ansehen noch archivieren; der Abruf ist ausgeschaltet.
- **Danach:** Ein Beleg aus dem Firmenpostfach zeigt in der Belegliste das Mail-Zeichen, und in den Angaben steht als Herkunft „Firmenpostfach“.
- **Was wegfällt oder schlechter wird:** Nichts.

## Definition of Done

Ein Anhang aus dem Firmenpostfach lässt sich unter Aufgaben ansehen und archivieren, und der Abruf läuft auf dem Server ohne Fehler.

## Wie geprüft wird

Automatische Tests mit erfundenen Daten decken fast alles ab; der echte Serverlauf wird nur qualitativ im Issue belegt.

## Kritische Anmerkungen

- Zusatz: Fällt nur das Firmenpostfach aus, laufen Bank und Zuordnung weiter; es gibt dann keinen Erfolgsstempel. Im Issue nicht verlangt.

## Freigabe-Frage

Soll ein Ausfall des Firmenpostfachs im täglichen Lauf Bank und Zuordnung weiterlaufen lassen, nur ohne Erfolgsstempel?

## Ampel

Ampel: rot
