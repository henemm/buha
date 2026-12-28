---
spec_file: docs/specs/fast/datum-englische-ordnungszahl.md
spec_sha256: bd1a94c63f4da49b0ee6c3fc855459d99d509bc5448b9566ec17b050ba265a6c
spec_frozen_sha256: e56bccc4132dbaf17bd6f1cd8bfd462d82e182b2c4d04e730a4152b8fdf5cc93
---

# PO-Briefing: 347-datum-ordnungszahl

- **Spec:** docs/specs/fast/datum-englische-ordnungszahl.md
- **Issue:** #347
- **Erstellt:** 2026-12-28

## Was gebaut wird

Zahlungen mit englischem Datum samt Ordnungszahl werden ihrer Rechnung zugeordnet.

## Sichtbare Änderung

- **Heute:** Eine Zahlung steht unter „Zahlungen ohne Beleg“, obwohl ihre Rechnung im Bestand liegt, wenn das Datum „30th November 2026“ lautet.
- **Danach:** Dieselbe Zahlung verschwindet aus dieser Liste, weil das Datum als 30.11.2026 erkannt wird.
- **Was wegfällt oder schlechter wird:** Nichts.

## Definition of Done

Die Zahlung mit „30th November 2026“ verschwindet unter „Zahlungen ohne Beleg“, und die Tests sind grün.

## Wie geprüft wird

Automatische Tests prüfen das Datumslesen; dass die Zahlung am Server verschwindet, belegen nur Kommentare in #347.

## Kritische Anmerkungen

- Der Fall „Rechnung trotz Absenderangabe“ ist laut Spec nicht hier, sondern in #350.
- AC-3 und AC-4 haben keinen automatischen Test; die Server-Belege habe ich nicht geprüft.
- Die Testfälle nennen 1st bis 3rd und 30th; 11th bis 13th fehlen.

## Freigabe-Frage

Soll #347 mit der reinen Datumskorrektur geschlossen werden, obwohl der Absender-Fall nach #350 wandert?

## Ampel

Ampel: rot

## Klärung durch den Tech Lead (28.12.2026, nach dem Briefing)

- Die rote Ampel beruht auf einer Annahme, die nicht zutrifft: #347 wird mit dieser Korrektur **nicht** geschlossen. Es bleibt offen, bis #350 und #351 (beide als Teile an #347 gehängt) ausgeliefert und am Server belegt sind. Der Absender-Fall war laut Server-Befund kein Ladefehler: Die Rechnung wurde gefunden, lag schon bei DATEV, und nur das Datum fehlte. Das löst diese Spec. Der zweite Absender-Fall (Bestätigungsmail ohne Rechnungswort) ist #350.
- 11th, 12th und 13th geprüft: werden gelesen (gleiche Regel wie 30th).
- AC-3/AC-4: am Server belegt, siehe Kommentare in #347 vom 28.12.2026.
