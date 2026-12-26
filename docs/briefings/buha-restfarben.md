---
spec_file: docs/specs/fast/restfarben.md
spec_sha256: c77adb031707063b154a4d347d10341b1df4aa0b22413a8e15970a182fd10b51
spec_frozen_sha256: 12b5e6ec33e64b1e8b4629aec8e5a8913cd19842951d8461c90fec77176d427e
---

# PO-Briefing: buha-restfarben

- **Spec:** docs/specs/fast/restfarben.md
- **Issue:** #174
- **Erstellt:** 2026-12-26

## Was gebaut wird

Home-Bildschirm-Symbol, App-Hintergrundfarben und Anmelde-Mail erscheinen in der neuen grünen Palette.

## Sichtbare Änderung

- **Heute:** Symbol und Anmelde-Mail sind blau, die App-Hintergrundfarbe ist bläulich-grau.
- **Danach:** Das Symbol hat grüne Fläche und grünen Haken, der Beleg bleibt weiß. In der Mail steht der Anmeldecode grün auf hellem, grünlich-grauem Grund.
- **Was wegfällt oder schlechter wird:** Nur die blauen Farben. Form des Symbols, Betreff und Wortlaut der Mail bleiben.

## Definition of Done

Auf dem Server zeigen neu hinzugefügtes Symbol und neue Anmelde-Mail Grün statt Blau.

## Wie geprüft wird

Automatische Tests prüfen Farbwerte und unveränderten Mailtext; wie Symbol und Mail wirklich aussehen, zeigt nur die Sichtprüfung.

## Kritische Anmerkungen

- Bei Symbolen mit durchsichtiger Ecke erkennt der automatische Test nicht, ob sie noch blau sind.
- Ein bereits abgelegtes Symbol bleibt womöglich blau, bis du es neu zum Home-Bildschirm hinzufügst.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
