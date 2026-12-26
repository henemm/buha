---
spec_file: docs/specs/fast/zuordnung-namensbruecke.md
spec_sha256: 149431c4bd2b446b785682f38328f500f2fd6526f0899b1b9bd14476fcc41919
spec_frozen_sha256: 1bf4a5b8ed57d6e08b14e397906be4cb91ed71430a837dce080d17cf03788168
---

# PO-Briefing: zuordnung-namensbruecke

- **Spec:** docs/specs/fast/zuordnung-namensbruecke.md
- **Issue:** #168
- **Erstellt:** 2026-12-26

## Was gebaut wird

Zahlungen werden automatisch einem Beleg zugeordnet, auch wenn Kontoname und Rechnungsaussteller verschieden lauten.

## Sichtbare Änderung

- **Heute:** Steht auf dem Konto „Bahn Vertrieb GmbH“, auf der Rechnung „Bahn Fernverkehr AG“, bleibt die Zahlung offen.
- **Danach:** Gibt es zu Betrag und Datum genau einen passenden Beleg, wird die Zahlung zugeordnet; spätere Fälle lernt das System daraus.
- **Was wegfällt oder schlechter wird:** Nichts.

## Definition of Done

Die Tests sind grün, die Lösung ist auf dem Server, und die Messung zeigt mindestens 98 % Genauigkeit bei weniger offenen Zahlungen.

## Wie geprüft wird

Erfundene Testfälle belegen jede Regel; die Wirkung auf echte Daten zeigt erst die Messung nach Auslieferung.

## Kritische Anmerkungen

- Fremdwährung, besseres Auslesen (#169) und Kontoblatt-Brücke bleiben draußen; die Spec begründet das mit Messung, deren Zahlen nur auf dem Server liegen.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
