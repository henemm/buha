---
spec_file: docs/specs/fast/beleg-gegenkonten-aufteilen.md
spec_sha256: bc4dc793819fd2931d1593803ebaacbd57c41987415bcea1d4e403cb95c2dea8
spec_frozen_sha256: 31158fb6514087561bba72a231077f15886d0b1333be3a4691275ea482fb6912
---

# PO-Briefing: beleg-gegenkonten-aufteilen

- **Spec:** docs/specs/fast/beleg-gegenkonten-aufteilen.md
- **Issue:** #8
- **Erstellt:** 2026-12-24

## Was gebaut wird

Der Dienst speichert Belege mit einem Steuersatz, aufgeteilt auf mehrere Gegenkonten, und bucht je Teil eine Zeile ins Quartalspaket.

## Sichtbare Änderung

- **Heute:** Ein Beleg mit einem Steuersatz und zwei Aufwandsarten geht mit nur einem Gegenkonto ins Paket.
- **Danach:** Über den Dienst teilbar (erfundenes Beispiel: 119,00 € als 80,00 € auf 6815 und 39,00 € auf 6805); das Paket hat zwei Zeilen mit gleichem Belegfeld. Stimmt die Summe nicht, wird nichts gespeichert.
- **Was wegfällt oder schlechter wird:** Nichts.

## Definition of Done

Ein erfundener Beleg lässt sich über den Dienst auf zwei Gegenkonten aufteilen und erscheint mit zwei Buchungszeilen gleichen Belegfelds im Quartalspaket.

## Wie geprüft wird

Automatische Tests prüfen Regeln, Speicherung, Paketzeilen und Übergabe-Vergleich; die Prüfansicht fehlt noch und ist nicht getestet.

## Kritische Anmerkungen

- Die Prüfansicht zeigt das Aufteilen erst mit Auslieferung 2; das Ticketziel „beim Prüfen“ ist damit noch nicht erfüllt.
- Gegenkonto-Aufteilung bei mehreren Steuersätzen zugleich ist ausgeschlossen; solche Belege bleiben wie bisher.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
