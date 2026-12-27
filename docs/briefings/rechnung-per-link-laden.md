---
spec_file: docs/specs/fast/rechnung-per-link-laden.md
spec_sha256: 6edcf0ad1639bdfefc080edeba900769fc6559f05704967565354c72d77a0ab6
spec_frozen_sha256: dd4d0d4a3c5b46358953fda3298cc795a9f80a2f8a748e68309d96ceb579a0af
---

# PO-Briefing: rechnung-per-link-laden

- **Spec:** docs/specs/fast/rechnung-per-link-laden.md
- **Issue:** #235
- **Erstellt:** 2026-12-27

## Was gebaut wird

BuHa lädt Rechnungen hinter öffentlichen Mail-Links selbst und archiviert sie samt Mail als Beleg.

## Sichtbare Änderung

- **Heute:** Jede Rechnungsmail ohne Betrag mit irgendeinem Link steht offen als „Rechnung per Link, nicht geladen“; geladen wird nichts.
- **Danach:** Führt ein rechnungsähnlicher Link ohne Anmeldung zu einem PDF oder einer E-Rechnung, liegt sie samt Mail im Archiv. Sonst steht ein genauer Grund da, etwa „Rechnung nur im Kundenportal“.
- **Was wegfällt oder schlechter wird:** Mails mit nur anderen Links (Signatur, Webseite) heißen nicht mehr „per Link“, sondern „Belegwort ohne Betrag oder Nummer“. Links ohne Rechnungswort in der Adresse werden nie geladen.

## Definition of Done

Rechnungen mit direktem Link liegen im Archiv, übrige offene „per Link“-Einträge tragen einen genauen Grund, und der tägliche Lauf auf dem Server nutzt es.

## Wie geprüft wird

Tests mit erfundenen Mails und Antworten belegen AC-1 bis AC-10; der echte Nachlauf auf dem Server wird nur in Worten im Issue belegt.

## Kritische Anmerkungen

- Zusatz: Nur Links mit Rechnungswort in der Adresse werden geöffnet; eine Rechnung hinter unauffälligem Link bleibt unentdeckt.
- Das Zuordnen zur Zahlung, im Issue genannt, ist in der Spec nicht eigens behandelt.
- AC-11 (Nachlauf auf dem Server) hat keinen automatischen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
