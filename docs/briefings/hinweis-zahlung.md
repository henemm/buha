---
spec_file: docs/specs/fast/hinweis-zahlung.md
spec_sha256: fec12c9221f1563fdfcdd52550840f6359de9d776824496cd3189d57c7e34254
spec_frozen_sha256: eb7b9e33ec671c2ccf149ae3a4fee00227a31e72d14693a8b3be67f663f20617
---

# PO-Briefing: hinweis-zahlung

- **Spec:** docs/specs/fast/hinweis-zahlung.md
- **Issue:** #205
- **Erstellt:** 2026-12-27

## Was gebaut wird

Zu einer Zahlung ohne Beleg lässt sich ein Hinweis speichern, den eine Regel zu einem bestätigbaren Vorschlag deutet.

## Sichtbare Änderung

- **Heute:** Die Zahlungsliste im Quartalspaket hat Spalten bis „Grund“. Freie Hinweise gibt es nicht.
- **Danach:** Nach „Grund“ steht die neue Spalte „Hinweis“, etwa „Steuervorauszahlung, braucht keinen Beleg“, wenn der Vorschlag übernommen wurde. Sonst bleibt sie leer.
- **Was wegfällt oder schlechter wird:** Nichts. Das Hinweisfeld im Zahlungskasten kommt noch nicht; es folgt mit #208.

## Definition of Done

Ein erfundener Hinweis wird im lokalen Dienst zum Vorschlag, lässt sich übernehmen oder verwerfen und erscheint im Paket; ausgeliefert.

## Wie geprüft wird

Automatische Tests prüfen Regel, Schnittstelle und Paketspalte mit erfundenen Sätzen; die Bedienoberfläche wird hier nicht geprüft.

## Kritische Anmerkungen

- Oberfläche samt UI-Test fehlt, per Tech-Lead-Entscheidung nach #208 verschoben: Der PO sieht in der App noch nichts.
- Ins Paket geht nur der Hinweis übernommener Vorschläge; verworfene oder wartende Hinweise erscheinen dort nicht.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
