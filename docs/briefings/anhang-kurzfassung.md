---
spec_file: docs/specs/fast/anhang-kurzfassung.md
spec_sha256: 74a0fbacd353b4ba2a502b2c923ce902763d9c5b17a5acdceb6da1f70e606df4
spec_frozen_sha256: d0af21f669f5c370d7f558a7dab85341951fd0d7331e4c10809dc71319fcc93e
---

# PO-Briefing: anhang-kurzfassung

- **Spec:** docs/specs/fast/anhang-kurzfassung.md
- **Issue:** #359
- **Erstellt:** 2026-12-28

## Was gebaut wird

Offene Anhänge zeigen in Liste und Detail eine Kurzfassung: an wen, wofür, Betrag, Datum, Nummer und was zu tun ist.

## Sichtbare Änderung

- **Heute:** Die Liste zeigt Absender, Betreff, Dateiname und den technischen Grund. Den Inhalt sieht man nur im geöffneten Anhang.
- **Danach:** Zweite Zeile: „Mustermann GmbH · 119,00 € · Büromaterial“, dritte Zeile: „Rechnung im Konto prüfen und zuordnen“. Das Detail zeigt oben sechs Angaben.
- **Was wegfällt oder schlechter wird:** In der Liste verdrängt die Kurzfassung den Betreff und den technischen Grund, sofern eine Kurzfassung vorliegt. Beides steht weiter im Detail; die Suche findet den Betreff weiterhin.

## Definition of Done

Offene Anhänge tragen nach dem täglichen Lauf am Server eine Kurzfassung, sichtbar in Liste und Detail.

## Wie geprüft wird

Tests mit Attrappe weisen Speichern, Zusammenführen und Anzeige nach; die Servermessung bleibt manuell.

## Kritische Anmerkungen

- Abweichung: Ticket sagt „kein zusätzlicher Aufruf“; Spec fragt Bestandseinträge einmal extra bei Claude nach. Folge: einmalige zusätzliche Abo-Aufrufe.
- Liste zeigt Kurzfassung statt Betreff und technischem Grund; beides wandert ins Detail.
- Servermessung (AC-6) hat keinen automatischen Test, nur manuelle Zählung.

## Freigabe-Frage

Darf BuHa für schon vorhandene offene Anhänge einmalig je einen zusätzlichen Claude-Aufruf nachholen, obwohl das Ticket keinen zusätzlichen Aufruf wollte?

## Ampel

Ampel: rot
