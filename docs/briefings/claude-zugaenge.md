---
spec_file: docs/specs/fast/claude-zugaenge.md
spec_sha256: 4755e7162e086cf21c0e5cef08cdb1fa5899a85f0179d5014bb905e0725a7fd6
spec_frozen_sha256: 7ec9b4002f687eacaef94a1164d173f4f82eb7a2d6cfb0cd7808d214774318be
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
- A (Konto-Menü, Tech-Lead-Empfehlung) wartet auf Vorhaben #266; B (Kopfzeilenknopf) startet sofort, füllt aber die Kopfzeile.

## Freigabe-Frage

Soll der Einstieg ins Claude-Fenster ein Eintrag im Konto-Menü (A, wartet auf #266) oder ein eigener Kopfzeilenknopf (B) sein?

## Ampel

Ampel: rot
