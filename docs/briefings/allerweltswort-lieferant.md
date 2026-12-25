---
spec_file: docs/specs/fast/allerweltswort-lieferant.md
spec_sha256: 7edc0bc5b8349cb035f6ce8c4a8aeddb58b42d6aeee29f5adf640ae763729b97
spec_frozen_sha256: 7a2c0e015497fb07e1ee520dac8bc10e3dad24b8cada43f28f75c69a257f3492
---

# PO-Briefing: allerweltswort-lieferant

- **Spec:** docs/specs/fast/allerweltswort-lieferant.md
- **Issue:** #79
- **Erstellt:** 2026-12-25

## Was gebaut wird

Gewöhnliche Firmenwörter wie „business“ oder „center“ machen einen Lieferanten im Buchungsvorschlag nicht mehr mehrdeutig.

## Definition of Done

Der erfundene Beispielfall liefert das richtige Konto statt „Lieferant mehrdeutig“, und der Gesamtdurchlauf auf dem Server zeigt die Ursache nicht mehr.

## Wie geprüft wird

Neue Tests mit erfundenen Daten (erst rot, dann grün) belegen die Fälle; die Wirkung auf echte Belege zeigt nur der Serverdurchlauf danach.

## Kritische Anmerkungen

- Gelöst über eine feste Liste von neun Wörtern, nicht für „alle häufigen Wörter“; andere gewöhnliche Wörter (etwa „services“) bleiben ungelöst.
- Serverdurchlauf (AC-5) ist nachgelagert und nicht automatisch getestet; Prüfung erfolgt erst nach Auslieferung.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
