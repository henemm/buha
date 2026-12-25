---
spec_file: docs/specs/fast/kursdifferenz-fremdwaehrung.md
spec_sha256: ebf25930c9b78cbd52af6a0bf676dca79a17b1bf526d3553694086155a4b7b3c
spec_frozen_sha256: 8def4b2c6fd1aa95019b3d221ae5416b91b02aac8c079cc1b00d8f2ab8172aaf
---

# PO-Briefing: kursdifferenz-fremdwaehrung

- **Spec:** docs/specs/fast/kursdifferenz-fremdwaehrung.md
- **Issue:** #140
- **Erstellt:** 2026-12-25

## Was gebaut wird

Das Quartalspaket rechnet Fremdwährungsbelege zum EZB-Tageskurs um und bucht die Differenz zur Zahlung als eigene Kursdifferenz.

## Sichtbare Änderung

- **Heute:** Ein Dollar-Beleg steht im Paket mit dem Betrag der zugeordneten Zahlung, zum Beispiel 18,55 €.
- **Danach:** Der Beleg steht mit dem EZB-Betrag des Belegtags, zum Beispiel 18,52 €. Dazu kommt eine zweite Buchung über 0,03 € auf dem Kursdifferenzkonto, mit gleicher Belegnummer.
- **Was wegfällt oder schlechter wird:** Nichts. Ohne Kurs oder ohne Zahlung bleibt der Beleg offen, mit eigenem Grund.

## Definition of Done

Das Paket enthält Fremdwährungsbelege zum EZB-Betrag mit Kursdifferenz-Buchung, auf dem Server ausgeliefert, und die Messung am eigenen Bestand deckt sich mit dem Steuerbüro.

## Wie geprüft wird

Automatische Tests mit erfundenen Kursen prüfen jede Regel; ob die Beträge zum Steuerbüro passen, zeigt erst die Messung nach der Auslieferung.

## Kritische Anmerkungen

- Das Kursdifferenzkonto muss in der Server-Konfiguration eingetragen sein, sonst bricht die Paketerzeugung bei einer Differenz ab. Das Konto wird vor dem ersten Paketlauf gesetzt und geprüft; ein Konto genügt, weil das Steuerbüro Gewinn und Verlust auf demselben Konto bucht.
- Nicht enthalten: Sammel- und Teilzahlungen sowie Anzeige der Kursdifferenz in BuHa; beides bleibt offen.
- Der Abgleich mit dem Steuerbüro (AC-10) ist nur nachgelagert prüfbar, nicht vor der Freigabe.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
