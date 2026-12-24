---
spec_file: docs/specs/fast/steuer-aufteilen-oberflaeche.md
spec_sha256: 87a6c39d8c232e68e0f63dc56d642603a8547f0a8be4b7ebe8b61db3522a9ba3
spec_frozen_sha256: bbb5d51c2e4c617c6f208126e02be46b5d1c9a6a3dc2c1e799582964a6528356
---

# PO-Briefing: steuer-aufteilen-oberflaeche

- **Spec:** docs/specs/fast/steuer-aufteilen-oberflaeche.md
- **Issue:** #3
- **Erstellt:** 2026-12-24

## Was gebaut wird

Beim Prüfen teilt der Betreiber einen Beleg mit mehreren Steuersätzen selbst auf; je Steuersatz entsteht eine Buchungszeile.

## Sichtbare Änderung

- **Heute:** Bei Belegen mit mehreren Steuersätzen steht nur der Hinweis, das Aufteilen komme später; „Stimmt so“ bestätigt nur Lieferant und Konto.
- **Danach:** Der Kasten „Steuer aufteilen“ zeigt den Gesamtbetrag, je Steuersatz eine Zeile mit Betrag und Steuer sowie den Restbetrag. Beispiel: 39,25 €, davon 17,85 € bei 19 % (Steuer 2,85 €), Rest 21,40 € bei 7 %. „Stimmt so“ geht erst bei Restbetrag 0,00 €.
- **Was wegfällt oder schlechter wird:** Der alte Hinweis „Das Aufteilen … kommt in einem späteren Schritt“ und der Satz „Der Beleg bleibt für das Aufteilen vorgemerkt“ entfallen. Sonst nichts.

## Definition of Done

Ein Beleg mit 7 % und 19 % lässt sich aufteilen, bei Restbetrag 0,00 € bestätigen und erscheint danach gebucht.

## Wie geprüft wird

Browser-Tests (Chromium, WebKit, schmal und breit, hell und dunkel) mit erfundenem Beleg und echtem Dienst; die Gestaltung sichtet der Entwickler selbst.

## Kritische Anmerkungen

- Neue, im Entwurf nicht gezeigte Texte: „Bitte einen Betrag wie 17,85 eintragen.“ und die Beschriftung „Entfernen“ am ×.
- Beim Blättern beginnt die Aufteilung neu aus dem Vorschlag; bereits eingetippte Beträge gehen verloren.
- Belege ohne bekannten Betrag bleiben wie heute offen und lassen sich nicht aufteilen.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
