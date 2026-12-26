---
spec_file: docs/specs/fast/postfach-rueckwirkend.md
spec_sha256: 9c0c5ccdf620ac7286cc71b4b51977299fa9b8fd1fb7f0dcdf17281561f3215f
spec_frozen_sha256: a36f5221aa0496fdc284557263b8ba98f15d573096719e667a30a1c6005b75c7
---

# PO-Briefing: postfach-rueckwirkend

- **Spec:** docs/specs/fast/postfach-rueckwirkend.md
- **Issue:** #153
- **Erstellt:** 2026-12-26

## Was gebaut wird

Du kannst das Postfach nachträglich ab Zuordnungsbeginn nach Belegen durchsuchen, ohne doppelte Ablage.

## Sichtbare Änderung

- **Heute:** Mails aus der Zeit vor dem ersten Lauf wurden nie gelesen.
- **Danach:** Ein wiederholbarer Nachlauf liest sie, einschliesslich Vortag. Beispiel: Eine erkannte Rechnung landet im Archiv, ein unklarer Anhang bei „offene Anhänge“.
- **Was wegfällt oder schlechter wird:** Nichts.

## Definition of Done

Der Nachlauf lief auf dem Server einmal erfolgreich, und das Ergebnis steht ohne Zahlen als Kommentar am Ticket.

## Wie geprüft wird

Erfundene Mails prüfen Zeitraum, Doppelschutz, Ablage, Abbruch und täglichen Lauf, nicht die Erkennung deiner echten Belege.

## Kritische Anmerkungen

- Mails vom Vortag des Zuordnungsbeginns werden mit übernommen, als Zeitzonen-Puffer; sie können im Archiv landen.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
