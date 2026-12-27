---
spec_file: docs/specs/fast/claude-zugaenge.md
spec_sha256: 9dd7835110e377c51e1ad6701590fcea44eae9556b56d85184b01811dd0ee26c
spec_frozen_sha256: ba1c2f2ff55ee1e076e5418f720ca9f99245983d0ed0e80cc1bd25765c449c63
---

# PO-Briefing: claude-zugaenge

- **Spec:** docs/specs/fast/claude-zugaenge.md
- **Issue:** #284
- **Erstellt:** 2026-12-27

## Was gebaut wird

Ein Fenster „Claude“ in BuHa zeigt bestehende Claude-Verbindungen zum Trennen und erklärt, wie man Claude verbindet.

## Sichtbare Änderung

- **Heute:** In BuHa steht nirgends, wie man Claude verbindet. Trennen geht nur in claude.ai oder auf dem Server, und dort nur alle Verbindungen auf einmal.
- **Danach:** Ein Fenster „Claude“ zeigt je Verbindung eine Karte, etwa „Verbunden am 03.05.2026“ und „Zuletzt genutzt am 20.12.2026“, mit Knopf „Trennen“ samt Rückfrage. Dazu fünf Schritte zum Verbinden und die Adresse zum Kopieren.
- **Was wegfällt oder schlechter wird:** Nichts. Der Einstieg kommt neu dazu, entweder im Konto-Menü oder als Knopf in der Kopfzeile.

## Definition of Done

Das Fenster „Claude“ lässt sich öffnen, eine Verbindung nach Rückfrage trennen und die Adresse kopieren; die Tests sind grün.

## Wie geprüft wird

Automatische Tests belegen Anzeige, Trennen, Kopieren und Zugriffsschutz mit erfundenen Verbindungen; echte Claude-Anbindung wird nicht getestet.

## Kritische Anmerkungen

- Gegen Issue #284 geprüft (Tech Lead, 27.12.2026): Anleitung mit Adresse zum Kopieren, Liste mit Datum und „Trennen“ mit Rückfrage sind abgedeckt; „Welche Werkzeuge nur lesen“ ist schon gebaut und bleibt unverändert.
- Entschieden (Leitstand 27.12.2026, Bedienkonzept): A, Eintrag im Konto-Menü. Fenster und Logik entstehen zuerst, der Menüeintrag kommt, sobald das Konto-Menü (#266) da ist.

## Freigabe-Frage

Passt das Fenster „Claude“ im Konto-Menü so, wie beschrieben?

## Ampel

Ampel: grün
