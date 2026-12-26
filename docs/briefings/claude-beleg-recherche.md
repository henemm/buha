---
spec_file: docs/specs/eingang/beleg-recherche.md
spec_sha256: 70d6e5a793076211b61f83720b1f661a3dc6ce971dbc83750a313ac2f28aba18
spec_frozen_sha256: b40cc2129a8b2c2124939a77ec0ff80ae47260a8e9b34820a688d69a80e6f990
---

# PO-Briefing: claude-beleg-recherche

- **Spec:** docs/specs/eingang/beleg-recherche.md
- **Issue:** #173
- **Erstellt:** 2026-12-26

## Was gebaut wird

Claude sucht für Zahlungen ohne Beleg passende Belege und speichert Vorschläge mit Begründung, noch ohne Anzeige.

## Definition of Done

Erfundene Testzahlungen erhalten gespeicherte Vorschläge mit Begründung oder „nicht gefunden“; der Schalter bleibt aus, Zuordnung, Archiv und Merkliste bleiben unverändert.

## Wie geprüft wird

Automatische Tests mit erfundenen Daten und simuliertem Claude; echte Trefferqualität und Serverlauf weist erst die spätere Messung (#175) nach.

## Kritische Anmerkungen

- Ticket verlangt Messung, Serverlauf und DATEV-Quelle; die Spec liefert sie erst in Folgeschritten (#175, #176), #173 bleibt bis dahin offen.
- Deckel-Werte und Schwellen sind Startwerte; „sicher“ und „mittel“ gibt es erst nach der Messung.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
