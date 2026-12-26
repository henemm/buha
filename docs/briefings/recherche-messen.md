---
spec_file: docs/specs/fast/recherche-messen.md
spec_sha256: ca11074aa7373847f7b9952650cbe90e09dd1891c555d5fe0639c83ecd80add4
spec_frozen_sha256: 258ff0697305faed46ed3e2e35216b79adac8eda53a13a38bd029c419a74f552
---

# PO-Briefing: recherche-messen

- **Spec:** docs/specs/fast/recherche-messen.md
- **Issue:** #175
- **Erstellt:** 2026-12-26

## Was gebaut wird

Ein Messlauf auf dem Server zeigt, wie zuverlässig die Belegrecherche trifft, und schlägt die Schwellen „sicher“ und „mittel“ vor.

## Definition of Done

Die Messung lief auf dem Server, Schwellen sind eingetragen oder begründet leer, im Issue steht nur das Urteil in Worten.

## Wie geprüft wird

Tests mit erfundenen Daten belegen Zählung, Schwellenregel, Datenschutz und Nichtschreiben; der echte Serverlauf bleibt manuell.

## Kritische Anmerkungen

- Deckel-Startwerte werden nicht kalibriert, nur beurteilt; das Ticket verlangte Kalibrierung.
- Zahlen stehen nicht im Issue, sondern auf dem Server; ins Issue kommt nur ein Urteil in Worten.
- Zusätzlich: „sicher“ nie unter 60; bei Gleichstand mit der Regel werden keine Schwellen eingetragen.

## Freigabe-Frage

Ist es richtig, dass Zahlen nur auf dem Server liegen, Deckel-Startwerte unverändert bleiben und bei Regel-Gleichstand keine Schwellen eingetragen werden?

## Ampel

Ampel: rot
