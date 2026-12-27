---
spec_file: docs/specs/fast/zahlung-braucht-beleg.md
spec_sha256: 08070fa6dd5720491efad3eaa7240feb153b9d833f7a900cb700af3768ecb8a4
spec_frozen_sha256: 57e6910a8e02ce897342452bf01904ce4502f49d415e0e57a886ed91e65d8b26
---

# PO-Briefing: zahlung-braucht-beleg

- **Spec:** docs/specs/fast/zahlung-braucht-beleg.md
- **Issue:** #219
- **Erstellt:** 2026-12-27

## Was gebaut wird

Das Detail eines offenen Anhangs sagt immer, ob eine Zahlung im Konto diesen Beleg braucht.

## Sichtbare Änderung

- **Heute:** Nur wenn eine passende Zahlung ohne Beleg existiert, erscheint der Kasten „Gehört zu einer Zahlung?“. Sonst schweigt das Detail.
- **Danach:** Unter „Warum offen“ steht eine Zeile „Zahlung im Konto“, zum Beispiel „Beispiel Werkstatt GmbH, 4,90 €, 12.12., ohne Beleg“, „Schon belegt mit rechnung-118.pdf“, „Keine passende“ oder „Noch nicht prüfbar“.
- **Was wegfällt oder schlechter wird:** Nichts. Ohne eingestelltes Startdatum für den Kontoabgleich oder bei unlesbarer Datenbank erscheint die Zeile nicht.

## Definition of Done

Im Detail jedes offenen Anhangs steht die Zeile „Zahlung im Konto“ mit einem der vier Ergebnisse, in Hell, Dunkel, Desktop und Handy.

## Wie geprüft wird

Automatische Tests belegen alle elf Kriterien einschliesslich Browser-Darstellung; ob die Treffer fachlich stimmen, zeigt erst der Bildbeleg mit erfundenen Daten.

## Kritische Anmerkungen

- „Schon belegt“ greift nur bei gleicher Rechnungsnummer oder gleichem Betrag plus Datum; engere Regel als im Ticket, verpasst manche Doppelbelege.
- Neue Belege der letzten sieben Tage zeigen „Noch nicht prüfbar“ statt eines Ergebnisses; so im freigegebenen Entwurf.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
