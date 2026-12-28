---
spec_file: docs/specs/datev/neue-kreditoren-im-paket.md
spec_sha256: a1a104d7e4fd7d8cb25da68e50c7fb5b36cb237029f9f0f389a962e4b1ce00a9
spec_frozen_sha256: 6653a33af0ce3e79e416d725eacd86fc54efa049c0d6a7c5e35cf63f880a1629
---

# PO-Briefing: 376-lieferanten-ins-paket

- **Spec:** docs/specs/datev/neue-kreditoren-im-paket.md
- **Issue:** #376
- **Erstellt:** 2026-12-28

## Was gebaut wird

Die Anleitung im Quartalspaket nennt das Steuerbüro jeden neu in BuHa angelegten Lieferanten mit Nummer und Namen.

## Sichtbare Änderung

- **Heute:** Das Steuerbüro erfährt nicht, welche Lieferanten BuHa neu angelegt hat; die Nummern passen nicht zu seinem Bestand.
- **Danach:** Die Anleitung enthält den Abschnitt „NEUE KREDITOREN“, zum Beispiel „70012 Muster Druck GmbH“, mit der Bitte, sie vor dem Import anzulegen. Jeder Lieferant wird nur einmal genannt.
- **Was wegfällt oder schlechter wird:** Nichts. In der BuHa-Oberfläche ist die Änderung nicht sichtbar.

## Definition of Done

Ein Quartalspaket aus erfundenem Bestand nennt den neuen Lieferanten in der Anleitung, ein zweites Paket nennt ihn nicht mehr.

## Wie geprüft wird

Automatische Tests prüfen Nennung, einmalige Nennung, Probe, Altbestand und Abbruch; ob das Steuerbüro die Anleitung versteht, prüfen sie nicht.

## Kritische Anmerkungen

- Kein DATEV-Stammdatensatz, nur Nennung; vom Ticket als Alternative vorgesehen, Begründung steht in neuer Entscheidung ADR-0044 und im Ticket-Kommentar.
- Bei den Acceptance Criteria sind die Testverweise noch leer; sie werden erst nach der Testphase gefüllt.
- Ohne neue Belege oder Zahlungen entsteht kein Paket; neue Lieferanten warten dann aufs nächste.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
