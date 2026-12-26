---
spec_file: docs/specs/fast/postfach-rueckwirkend.md
spec_sha256: 1ea5ab0fc79a9910346cf596ee85e6b0a0db7baf04238ded1bf23e70bf3da17b
spec_frozen_sha256: ac35fcc4fcb3b8f8205aee3ab57ed0e31a060c2e7d1ccabdf7ca61a58fa5a40b
---

# PO-Briefing: postfach-rueckwirkend

- **Spec:** docs/specs/fast/postfach-rueckwirkend.md
- **Issue:** #153
- **Erstellt:** 2026-12-26

## Was gebaut wird

Du kannst das Postfach nachträglich ab Zuordnungsbeginn nach Belegen durchsuchen, ohne doppelte Ablage.

## Sichtbare Änderung

- **Heute:** Der tägliche Lauf sucht nur seit dem letzten Lauf; ältere Mails seit Zuordnungsbeginn können fehlen.
- **Danach:** Ein wiederholbarer Nachlauf liest sie, einschliesslich Vortag. Beispiel: Eine erkannte Rechnung landet im Archiv, ein unklarer Anhang bei den offenen Anhängen.
- **Was wegfällt oder schlechter wird:** Nichts.

## Definition of Done

Der Nachlauf lief auf dem Server einmal erfolgreich, und das Ergebnis steht ohne Zahlen als Kommentar am Ticket.

## Wie geprüft wird

Erfundene Mails prüfen Zeitraum, Doppelschutz, Ablage, Abbruch und täglichen Lauf, nicht die Erkennung deiner echten Belege.

## Kritische Anmerkungen

- Mails vom Vortag des Zuordnungsbeginns werden als Zeitzonen-Puffer mit übernommen und können im Archiv landen.
- Belege in Mails ohne Anhang findet auch der Nachlauf nicht; dafür gibt es Ticket #154.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
