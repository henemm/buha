---
spec_file: docs/specs/fast/recherche-datev-funde-kasten.md
spec_sha256: 535e6a29c9c1e0e38a8ec25b1ae6d90167c0f0c3a502c0ea344637a1c7efef6b
spec_frozen_sha256: 1e8d4514fb2476a712d25ba727e8f0441db1a01d731be80de33b1f4bd42b2842
---

# PO-Briefing: datev-funde-kasten

- **Spec:** docs/specs/fast/recherche-datev-funde-kasten.md
- **Issue:** #198
- **Erstellt:** 2026-12-27

## Was gebaut wird

Der Kasten „Passt einer dieser Belege?“ zeigt DATEV-Funde mit „Beleg liegt bei DATEV“, und du kannst sie bestätigen.

## Sichtbare Änderung

- **Heute:** DATEV-Funde der Recherche tauchen im Kasten nicht auf.
- **Danach:** Bei einer offenen Zahlung steht ein sicherer oder mittlerer DATEV-Fund mit Marke, Sicherheit und Begründung da. „Zuordnen“ bestätigt: „Zahlung bei DATEV gedeckt“, die Zahlung verschwindet aus den offenen.
- **Was wegfällt oder schlechter wird:** Nichts. Schwache DATEV-Funde bleiben ein Hinweis ohne „Zuordnen“.

## Definition of Done

In der lokal gestarteten App erscheint ein erfundener DATEV-Fund im Kasten, und Bestätigen deckt die Zahlung, ohne Archiv oder Zuordnung zu berühren.

## Wie geprüft wird

Automatische Tests mit erfundenen Daten decken alle acht Kriterien ab; echte DATEV-Belege und das Zusammenspiel mit dem parallelen Ablehnen (#179) prüfen sie nicht.

## Kritische Anmerkungen

- Der Einbau berührt denselben Kasten wie #179 (Vorschlag ablehnen); Konfliktgefahr, die Spec verlangt aktuellen Hauptstand.
- Zusätzlich zum Ticket: Postfach-Funde ohne Mail-Kennung ergeben 404; das ist der Folgepunkt aus #176.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
