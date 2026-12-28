---
spec_file: docs/specs/fast/auf-neueres-bei-offenem-text.md
spec_sha256: 87d6d51c9f4ed137d01fe61062b0bd4cc5d1988487eb280cd8fa33ce8c084bfd
spec_frozen_sha256: e0e25066b0302f2a0d0c995ebe653835b0939719f978f12e60f8384d44d3a775
---

# PO-Briefing: auf-neueres-bei-offenem-text

- **Spec:** docs/specs/fast/auf-neueres-bei-offenem-text.md
- **Issue:** #326
- **Erstellt:** 2026-12-28

## Was gebaut wird

Das Konto-Menü meldet eine wartende neue Version auch dann, wenn noch ungespeicherter Text offen ist.

## Sichtbare Änderung

- **Heute:** Wartet eine neue Version und ist Text ungespeichert, sagt „Auf Neueres prüfen“ fälschlich „Aktuell: Es gibt keine neuere Version.“
- **Danach:** Dort steht „Neue Version verfügbar – erst speichern, dann aktualisieren“. „Aktualisieren“ ist hervorgehoben, aber gesperrt; der Entwurf bleibt erhalten. Nach Speichern oder Leeren ist es wie bisher frei.
- **Was wegfällt oder schlechter wird:** Nichts. Die Karte „Neue Version verfügbar“ unten bleibt bei offenem Text weiter aus.

## Definition of Done

Bei wartender Version und offenem Text zeigt das Konto-Menü den neuen Satz, „Aktualisieren“ ist gesperrt, und die Änderung läuft auf dem Server.

## Wie geprüft wird

Automatische Browser-Tests belegen alle fünf Kriterien mit erfundenen Eingaben; echte Geräte und Produktivdaten prüfen sie nicht.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
