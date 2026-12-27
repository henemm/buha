---
spec_file: docs/specs/fast/tastatur-speichern.md
spec_sha256: ea5c293b34c8a3c17db8c02778b09e159b4beb395a93a632b9aa0fd90b2167df
spec_frozen_sha256: 5e281cc8975ef931a6dbbbef4ca324e015948bac6bdcaf4846f7af60184947d7
---

# PO-Briefing: tastatur-speichern

- **Spec:** docs/specs/fast/tastatur-speichern.md
- **Issue:** #282
- **Erstellt:** 2026-12-27

## Was gebaut wird

Auf dem iPhone zoomt die Ansicht beim Tippen nicht mehr, und Speichern bleibt bei offener Tastatur sichtbar.

## Sichtbare Änderung

- **Heute:** Tippen in ein Feld zoomt die Seite heran, die Tastatur verdeckt „Stimmt so“ und die Absende-Knöpfe.
- **Danach:** Felder haben mindestens 16 px Schrift, kein Zoom. Bei offener Tastatur haftet „Stimmt so“ knapp über der Tastatur; das fokussierte Feld wird in die Mitte gerückt.
- **Was wegfällt oder schlechter wird:** Nichts. Die Feldschrift wächst leicht von 15 auf 16 px.

## Definition of Done

Felder haben mindestens 16 px, und „Stimmt so“ liegt bei vorgetäuschter Tastatur vollständig im sichtbaren Bereich, in Chromium und WebKit.

## Wie geprüft wird

Automatische Browser-Tests in Chromium und WebKit mit vorgetäuschter Tastatur; eine echte iPhone-Tastatur wird nicht getestet.

## Kritische Anmerkungen

- Zusatz: Auch Absende-Knöpfe anderer Ansichten haften bei Tastatur unten, nicht nur „Stimmt so“; das Ticket nennt nur Speichern.
- Echtes iPhone-Verhalten bleibt ungeprüft; nur Simulation in WebKit.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
