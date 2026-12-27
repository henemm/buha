---
spec_file: docs/specs/fast/hinweis-claude.md
spec_sha256: 5568a88e29c1c3a84653dce24097070f8c7e9b527e7472f980d92693d8505ef6
spec_frozen_sha256: 6960fb572b2eb25dc55da086de5b5b1100ebee2b092735a1338e50c5cf7c7e24
---

# PO-Briefing: hinweis-claude-206

- **Spec:** docs/specs/fast/hinweis-claude.md
- **Issue:** #206
- **Erstellt:** 2026-12-27

## Was gebaut wird

Claude deutet Hinweise zu Zahlungen im Hintergrund und liefert einen Vorschlag zum Übernehmen oder eine Rückfrage.

## Sichtbare Änderung

- **Heute:** Ein Hinweis, den keine Regel deutet, bleibt auf „wartet“.
- **Danach:** Kurz nach dem Absenden erscheint ein Vorschlag oder eine Rückfrage im Verlauf, etwa „Gehört zur Rechnung vom 3.12. im Postfach“ führt zum Vorschlag, den passenden Beleg zuzuordnen.
- **Was wegfällt oder schlechter wird:** Nichts.

## Definition of Done

Erfundener Hinweis führt lokal mit Test-Claude zu Vorschlag oder Rückfrage, Übernehmen ordnet zu, die Entscheidungsnotiz steht, der Dienst läuft auf dem Server.

## Wie geprüft wird

Tests mit Attrappe-Claude belegen Vorschläge, Rückfragen, Fehlerfälle und Schutz vor fremden Anweisungen; echtes Claude und Oberfläche werden nicht getestet.

## Kritische Anmerkungen

- Antwortfeld und UI-Test kommen laut Zuschnitt im Ticket mit #208; bis dahin ist Antworten nur über die Schnittstelle möglich.
- Auf dem Server wird nur belegt, dass die Hintergrundaufgabe läuft und Claude antwortet, kein echter Hinweisdurchlauf.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
