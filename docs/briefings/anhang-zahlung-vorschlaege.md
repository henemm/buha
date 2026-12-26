---
spec_file: docs/specs/fast/anhang-zahlung-vorschlaege.md
spec_sha256: d522433fe90ada266152a236d9ebd796180077b8b5722ee09e73f332f968d5d4
spec_frozen_sha256: fe2089ba3e6dc963128b9418100999e15b240f92bff2bdf33386eda86e9963fc
---

# PO-Briefing: anhang-zahlung-vorschlaege

- **Spec:** docs/specs/fast/anhang-zahlung-vorschlaege.md
- **Issue:** #171
- **Erstellt:** 2026-12-26

## Was gebaut wird

Bei einem offenen Anhang oder einer offenen Mail bietet die App bis zu drei passende Zahlungen ohne Beleg zum Zuordnen an.

## Sichtbare Änderung

- **Heute:** Ein offener Anhang oder eine offene Mail zeigt nur die Knöpfe „Archivieren“ und „Weglassen“.
- **Danach:** Darüber steht der Kasten „Gehört zu einer Zahlung?“ mit passenden Zahlungen, je mit „Ansehen“ und „Zuordnen“. „Archivieren“ heißt dann „Ohne Zahlung archivieren“.
- **Was wegfällt oder schlechter wird:** Nichts. Ohne passende Zahlung bleibt alles wie heute, auch der Name „Archivieren“.

## Definition of Done

In der laufenden App zeigt ein offener Anhang oder eine offene Mail passende Zahlungen, und „Zuordnen“ legt sie unverändert ins Archiv und verbindet sie mit der Zahlung.

## Wie geprüft wird

Automatische Tests prüfen Regel, Datenabruf und Oberfläche mit erfundenen Daten; die Treffsicherheit bei echten Belegen bleibt ungeprüft.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
