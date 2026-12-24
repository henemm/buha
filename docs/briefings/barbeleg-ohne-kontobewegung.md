---
spec_file: docs/specs/fast/barbeleg-erkennen.md
spec_sha256: cde00513e4fa318c608ddc106529cad6f875c066fb7bf799fcbf3437b8693895
spec_frozen_sha256: d18ec8747b39e686569830ba54ef3cd070ddba1c5aec6d0fe0f6b60296702e2b
---

# PO-Briefing: barbeleg-ohne-kontobewegung

- **Spec:** docs/specs/fast/barbeleg-erkennen.md
- **Issue:** #9
- **Erstellt:** 2026-12-24

## Was gebaut wird

Bar bezahlte Quittungen werden automatisch erkannt und wie „privat bezahlt“ gebucht, statt offen beim Lieferanten zu hängen.

## Sichtbare Änderung

- **Heute:** Eine Quittung mit „Bar bezahlt“ bleibt als offene Rechnung beim Lieferanten stehen, weil nie eine Bankzahlung kommt.
- **Danach:** Das Programm setzt beim Vorschlagen selbst die Markierung „privat bezahlt“. Das Quartalspaket bucht zum Beispiel 3,50 € Café gegen das Verrechnungskonto. In der Prüfansicht lässt sich die Markierung zurücknehmen.
- **Was wegfällt oder schlechter wird:** Nichts. Nur der dauerhaft offene Lieferantenposten für Barbelege entfällt, wie gewollt.

## Definition of Done

Ein erfundener Barbeleg läuft vom Vorschlag bis ins Paket gegen das Verrechnungskonto, Tests sind grün, und die Fehlalarm-Messung auf dem Server ist ohne Befund.

## Wie geprüft wird

Automatische Tests mit erfundenen Texten decken alle neun Kriterien ab; Fehlalarme im echten Bestand prüft nur die manuelle Messung auf dem Server.

## Kritische Anmerkungen

- Der Issue-Text war nicht abrufbar; geprüft wurde gegen die Kurzfassung im Auftrag.
- Zusatz: Debitorenbelege werden bewusst nie markiert; zurückgenommene Markierungen bleiben dauerhaft zurückgenommen.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
