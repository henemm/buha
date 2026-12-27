---
spec_file: docs/specs/fast/rechnungsabruf-anbieter.md
spec_sha256: 7d945c9f3877a23ed6d4805b6fc0a944edfb4aa21327a5fba6518677526bdac3
spec_frozen_sha256: d79bbeabaa9ccb26cea54535e2c8273a1c67a5636311ed1bb44a5e4731833685
---

# PO-Briefing: rechnungsabruf-anbieter

- **Spec:** docs/specs/fast/rechnungsabruf-anbieter.md
- **Issue:** #243
- **Erstellt:** 2026-12-27

## Was gebaut wird

GitHub-Quittungen kommen automatisch ins Belegpostfach, die drei fehlenden werden nachgeholt, eine Anleitung nennt Wege für weitere Anbieter.

## Sichtbare Änderung

- **Heute:** Drei GitHub-Abbuchungen (Oktober bis Dezember 2026) stehen ohne Beleg da, weil GitHub die Quittung nur an das private Postfach schickt.
- **Danach:** GitHub schickt Quittungen auch an das Belegpostfach. Die drei Zahlungen bekommen ihren Beleg; jede künftige Monatsquittung wird im täglichen Lauf archiviert und zugeordnet.
- **Was wegfällt oder schlechter wird:** Nichts.

## Definition of Done

Die drei GitHub-Zahlungen Oktober bis Dezember 2026 haben ihren Beleg, und die nächste Monatsquittung landet automatisch im Belegpostfach.

## Wie geprüft wird

Tests mit erfundenen Daten sichern Empfang, Auslesen, Zuordnung; ob GitHub wirklich sendet, zeigt erst die nächste Quittung.

## Kritische Anmerkungen

- Ursprungsanfrage nur als Kurzfassung gelesen; Abgleich gegen Issue-Wortlaut unvollständig.
- Statt Abruf per Code: Einstellung bei GitHub; Kundenbereich-Weg nur beschrieben, nicht gebaut.
- AC-5 und AC-6 ohne automatischen Test, nur manuell auf dem Server belegbar.

## Freigabe-Frage

Genügt es, GitHub-Quittungen per Mail-Empfänger-Einstellung zu bekommen, statt dass BuHa Rechnungen selbst beim Anbieter per Zugang abholt?

## Ampel

Ampel: rot
