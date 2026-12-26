---
spec_file: docs/specs/fast/auslesen-datum-aussteller.md
spec_sha256: 657fd78d59765b267216f5eb3aa6cda93deb594e7c07963cb14644c30af3b370
spec_frozen_sha256: bbf11a5a03d5eb69a92037a64a4aa07c0db747797534b8ec697c943c3f62dee5
---

# PO-Briefing: auslesen-datum-aussteller

- **Spec:** docs/specs/fast/auslesen-datum-aussteller.md
- **Issue:** #169
- **Erstellt:** 2026-12-26

## Was gebaut wird

Belegdatum und Aussteller schlecht ausgelesener Text-Belege werden richtig erkannt, damit weniger Zahlungen offen bleiben.

## Sichtbare Änderung

- **Heute:** Bei Belegen mit Datum wie 03/04/2026 oder 05 März 2026 bleibt das Datum leer; als Aussteller steht manchmal eine Fußzeile oder Kennung.
- **Danach:** Euro-Belege mit 03/04/2026 ergeben den 3. April 2026, 05 März 2026 den 5. März; Aussteller ist die Firma, etwa „Muster GmbH“.
- **Was wegfällt oder schlechter wird:** Nichts, außer: Ein einzelnes 03/04/2026 bleibt bei Euro-Belegen nicht mehr leer, sondern wird als Tag/Monat gelesen.

## Definition of Done

Die Messung zeigt höhere Quoten für Datum und Aussteller, keine andere Angabe sinkt, und die Zuordnung bleibt bei mindestens 98 Prozent Genauigkeit.

## Wie geprüft wird

Tests mit erfundenen Texten je Anforderung plus Messung am Server-Bestand; die Wirkung auf echte Belege zeigt nur die Messung, nicht die Tests.

## Kritische Anmerkungen

- Euro-Daten wie 03/04/2026 werden als Tag/Monat angenommen; Fehlgriffe sind möglich, bisher blieb das Datum leer. Die Messung prüft das.
- Die Zuordnungsmessung (98 Prozent) ist erst auf dem Stand mit #168 möglich; bis dahin ist die Wirkung auf offene Zahlungen unbelegt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
