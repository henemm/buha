---
spec_file: docs/specs/fast/steuer-aufteilen-speicher.md
spec_sha256: caacc4addea8a2938af518e89690212377704809c3a5dc6e030bb7a9f844add0
spec_frozen_sha256: 071d719a8cdb9324e1bbf06e72be9b0a45434f0496679775527e0da9cfc7afa1
---

# PO-Briefing: steuer-aufteilen-speicher

- **Spec:** docs/specs/fast/steuer-aufteilen-speicher.md
- **Issue:** #3
- **Erstellt:** 2026-12-24

## Was gebaut wird

Der Dienst speichert von Hand aufgeteilte Steuersätze eines Belegs, bucht ihn und nimmt je Teil einen Posten ins Quartalspaket.

## Sichtbare Änderung

- **Heute:** Ein Beleg mit mehreren Steuersätzen bleibt offen und fehlt im Quartalspaket.
- **Danach:** Wird er über den Dienst aufgeteilt (erfundenes Beispiel: 39,25 € als 21,40 € bei 7 % und 17,85 € bei 19 %), gilt er als gebucht und steht mit zwei Posten im Paket. Eine abweichende Steuer (höchstens 0,10 € Abstand) steht in der Textliste.
- **Was wegfällt oder schlechter wird:** Nichts.

## Definition of Done

Ein erfundener Beleg mit zwei Steuersätzen lässt sich über den Dienst aufteilen, gilt als gebucht und erscheint mit zwei Posten im Quartalspaket.

## Wie geprüft wird

Automatische Tests prüfen jede Regel und den Paketinhalt; die Prüfansicht ist nicht Teil davon und zeigt das Aufteilen noch nicht.

## Kritische Anmerkungen

- Teile sind vorerst nicht Pflicht (Entwurf: Pflicht), sonst bräche die Claude-Anbindung; Pflicht folgt mit Auslieferung 2.
- Das Aufteilen ist bis Auslieferung 2 nur über den Dienst möglich; die Prüfansicht zeigt weiter den alten Hinweis.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
