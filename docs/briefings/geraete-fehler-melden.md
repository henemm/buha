---
spec_file: docs/specs/fast/geraete-fehler-melden.md
spec_sha256: c47dd8592544ece884f6a113416ecdd29da92fa51f1c69f04a5f0e7aa60593de
spec_frozen_sha256: 396ee52aa9f2e308621a11441efba647de743e6807cc6d66f1ed51e4a31c9284
---

# PO-Briefing: geraete-fehler-melden

- **Spec:** docs/specs/fast/geraete-fehler-melden.md
- **Issue:** #286
- **Erstellt:** 2026-12-27

## Was gebaut wird

Die App schreibt Fehler und Hänger ohne Belegdaten mit und schickt sie beim nächsten Kontakt an den BuHa-Dienst.

## Definition of Done

Nach einem Aufruf der App stehen auf dem Server Zeilen zu Start und Anfragen, ohne Belegdaten, und die Tests laufen grün.

## Wie geprüft wird

Browser-Tests mit erfundenen Daten belegen Ankunft, Datenfreiheit und Ausfallsicherheit; ob echte Fehlertexte unvorhergesehene Inhalte tragen, zeigt nur der Betrieb.

## Kritische Anmerkungen

- Fehlermeldungen werden nach Mustern bereinigt (Adressen, lange Zahlen); freie Namen oder kurze Beträge darin könnten durchrutschen.
- Aufbewahrung 60 Tage und Gerätespeicher 7 Tage sind Spec-Festlegungen; die Anfrage sagt nur „eine Zeit lang“.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
