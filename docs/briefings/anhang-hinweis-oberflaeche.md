---
spec_file: docs/specs/fast/hinweis-anhang-oberflaeche.md
spec_sha256: f15a2c250ca7421d86aae64856af598e177ca3224c5ed5432d9749eb641ffffa
spec_frozen_sha256: 68bbec7e0dcc866c10f2c4bee0f062376f4cfe0916b69b7076e6fce4c7a387e9
---

# PO-Briefing: anhang-hinweis-oberflaeche

- **Spec:** docs/specs/fast/hinweis-anhang-oberflaeche.md
- **Issue:** #215
- **Erstellt:** 2026-12-27

## Was gebaut wird

Im Detail eines offenen Anhangs erscheint der Kasten „Hinweis an Claude“ wie bei der Zahlung, samt Stand-Marke in der Anhangszeile.

## Sichtbare Änderung

- **Heute:** Im Detail eines offenen Anhangs gibt es kein Feld für Hinweise an Claude und keine Marke in der Zeile.
- **Danach:** Unter den Angaben steht derselbe Kasten wie bei der Zahlung. Man schreibt etwa „Privates Foto“, Claude schlägt „Weglassen“ vor, und man übernimmt oder verwirft. In der Zeile zeigt eine Marke („Vorschlag“, „Rückfrage“, „Claude liest …“, „Nicht gedeutet“) den Stand. Bei „Zuordnen“ nennt die Karte Gegenpartei, Betrag und Datum der Zahlung.
- **Was wegfällt oder schlechter wird:** Nichts. Der Kasten bei der Zahlung und die Knöpfe Archivieren, Weglassen, Zurückholen bleiben unverändert.

## Definition of Done

Hinweis, Vorschlag, Übernehmen, Rückfrage und Antwort sind mit erfundenem Anhang im Browser durchgespielt, Tests grün, Funktion auf dem Server aktiv.

## Wie geprüft wird

Automatische Browser-Tests decken alle neun Kriterien ab; sie belegen das Verhalten, nicht Optik oder Gefallen.

## Kritische Anmerkungen

- Die Spec verweist für Verlauf, Marken und Fehler auf die Zahlungs-Spec; wer sie nicht kennt, sieht dort die Einzelheiten.
- Ursprungsanfrage lag nur als Kurztext vor; Abgleich gegen diesen, keine Abweichung gefunden.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
