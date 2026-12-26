---
spec_file: docs/specs/fast/nachsuche-belegquelle.md
spec_sha256: f77f10d7b3c5e08ba84b108af7571825fbbf1b8e47ce27b3b88feaaa2837cab5
spec_frozen_sha256: 3b7102abe96a3826b607b615270d484936f4eb2741ad1d0a2349e87ea696cbbb
---

# PO-Briefing: issue-159-nachsuche

- **Spec:** docs/specs/fast/nachsuche-belegquelle.md
- **Issue:** #159
- **Erstellt:** 2026-12-26

## Was gebaut wird

Für jede offene Zahlung sucht die App im Postfach gezielt bei bekannten Absendern nach dem fehlenden Beleg.

## Sichtbare Änderung

- **Heute:** Ungekennzeichnete Mails bekannter Lieferanten werden nicht gefunden; die Zahlung bleibt ohne Beleg offen.
- **Danach:** Der tägliche Lauf sucht je offener Zahlung im Zeitfenster um den Zahltag. Eine erkannte Rechnung landet im Archiv, Unklares unter den offenen Anhängen.
- **Was wegfällt oder schlechter wird:** Nichts.

## Definition of Done

Der Serverlauf der Nachsuche endet einmal erfolgreich, und Funde erscheinen als Beleg oder offener Anhang.

## Wie geprüft wird

Tests mit erfundenen Zahlungen und Mails belegen Suche, Aufnahme und Wiederholungsgrenze; der Serverlauf wird nur manuell bestätigt.

## Kritische Anmerkungen

- Gesucht wird nur bei Gegenparteien, von denen schon ein Beleg per Mail zugeordnet wurde; neue Lieferanten bleiben unberücksichtigt.
- Nach Zahltag plus 8 Tagen wird nicht mehr gesucht; später eintreffende Mails werden nicht gefunden.
- AC-12 (Serverlauf) hat keinen automatischen Test, nur manuelle Abnahme.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
