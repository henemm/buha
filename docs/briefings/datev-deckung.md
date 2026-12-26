---
spec_file: docs/specs/fast/datev-deckung.md
spec_sha256: 2968a5a4621ca6196867217c7ac2d824056ce00724f61e76730e1f75caea4bf0
spec_frozen_sha256: b02f3c09df26e1e7a5f9b0d77dd2696d0feffc4cb2137f45937135542b58e15c
---

# PO-Briefing: datev-deckung

- **Spec:** docs/specs/fast/datev-deckung.md
- **Issue:** #156
- **Erstellt:** 2026-12-26

## Was gebaut wird

Zahlungen, deren Beleg im DATEV-Bestand liegt, zählen als gedeckt und stehen nicht mehr unter „ohne Beleg“.

## Sichtbare Änderung

- **Heute:** Eine Zahlung mit Beleg nur im DATEV-Bestand steht in der Aufgabenliste als „ohne Beleg“ und zählt bei der Übergabe als offen.
- **Danach:** Die Aufgabenliste zeigt stattdessen eine eigene Zeile, etwa „3 weitere liegen bei DATEV“. Die Übergabe zählt diese Zahlungen nicht mehr als offen.
- **Was wegfällt oder schlechter wird:** Nichts. Die Zahlungen verschwinden aus „ohne Beleg“, bleiben aber über die neue Zeile sichtbar. Das Archiv bleibt unverändert.

## Definition of Done

In der lokal gestarteten Web-App zeigt die Aufgabenliste mit erfundenen Daten die DATEV-Zeile, und gedeckte Zahlungen fehlen unter „ohne Beleg“.

## Wie geprüft wird

Automatische Tests mit erfundenen Daten decken AC-1 bis AC-6 ab; die sichtbare Zeile (AC-7) wird nur per Bildschirmfoto belegt.

## Kritische Anmerkungen

- Zusatz: Die eigene Zeile „n weitere liegen bei DATEV“ und die Übergabe-Zählung stehen nicht wörtlich im Ticket, folgen aber dem Ziel.
- Sammel- und Teilzahlungen gegen den Bestand sind ausgeschlossen; solche Zahlungen bleiben weiter „ohne Beleg“.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
