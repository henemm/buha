---
spec_file: docs/specs/fast/hinweis-zahlung-oberflaeche.md
spec_sha256: 0287e9469b32df6e8c84849e48daa71bdce2657a2d77fce8771edc2f84f06cd0
spec_frozen_sha256: 6d568a0a4c669d806a48fb61fc0869cb4e618bb3ae0c863e2c0be099c41f1be6
---

# PO-Briefing: hinweis-zahlung-oberflaeche

- **Spec:** docs/specs/fast/hinweis-zahlung-oberflaeche.md
- **Issue:** #208
- **Erstellt:** 2026-12-27

## Was gebaut wird

Bei Zahlungen ohne Beleg schreibt der Betreiber Claude einen Hinweis, sieht den Verlauf und übernimmt oder verwirft Vorschläge.

## Sichtbare Änderung

- **Heute:** Im Detail einer Zahlung gibt es kein Feld für Hinweise an Claude und keinen Hinweis-Verlauf.
- **Danach:** Direkt unter den Angaben steht der Kasten „Hinweis an Claude“ (Entwurf A). Man schreibt etwa „Steuervorauszahlung, braucht keinen Beleg“, darunter erscheint Claudes Vorschlag mit „Übernehmen“ und „Verwerfen“. In der Liste zeigt eine Marke („Vorschlag“, „Rückfrage“, „Claude liest …“, „Nicht gedeutet“), wo Claude steht.
- **Was wegfällt oder schlechter wird:** Nichts. Bestehende Knöpfe und Abläufe bleiben unverändert.

## Definition of Done

Hinweis, Vorschlag, Rückfrage, Übernehmen und Verwerfen sind mit erfundener Zahlung im Browser durchgespielt, Tests grün, Funktion auf dem Server aktiv.

## Wie geprüft wird

Automatische Browser-Tests decken alle neun Kriterien ab; sie belegen das Verhalten, nicht Optik oder Gefallen.

## Kritische Anmerkungen

- Issue-Text und Kommentare waren nicht lesbar; Abgleich nur gegen die Spec und die gemeldete Wahl von Entwurf A.
- Umsetzung beginnt erst, wenn die neue Aufgabenseite (#202) im Hauptstand ist; Verzögerung möglich.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
