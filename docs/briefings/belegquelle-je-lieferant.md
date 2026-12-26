---
spec_file: docs/specs/fast/belegquelle-je-lieferant.md
spec_sha256: 32e6e6ea940d4161a1cdb9bab6c98321631450798456629f8534d0f68d1e338d
spec_frozen_sha256: 692de0ca66af7b05e00673de7661af5685d8ea5549296adadb079a091579c6c8
---

# PO-Briefing: belegquelle-je-lieferant

- **Spec:** docs/specs/fast/belegquelle-je-lieferant.md
- **Issue:** #155
- **Erstellt:** 2026-12-26

## Was gebaut wird

Beim Wegklicken einer Zahlung lässt sich „Kein Beleg nötig“ für alle Zahlungen dieser Gegenpartei merken und später aufheben.

## Sichtbare Änderung

- **Heute:** „Kein Beleg nötig“ gilt nur für eine einzelne Zahlung; regelmäßige Zahlungen wie Steuer müssen jedes Mal einzeln weggeklickt werden.
- **Danach:** Unter den Gründen steht ein Kästchen „Für alle Zahlungen an Finanzamt merken“. Am Ende der Liste steht die Gruppe „Regeln: Kein Beleg nötig“ mit Name, Grund, Datum und „Aufheben“.
- **Was wegfällt oder schlechter wird:** Nichts. Betroffene Zahlungen verschwinden aus den Aufgaben, bleiben aber in der Quartalsübergabe sichtbar.

## Definition of Done

In der Web-App lässt sich eine Regel setzen, ihre Zahlungen verschwinden aus den Aufgaben, und „Aufheben“ bringt sie zurück.

## Wie geprüft wird

Automatische Tests mit erfundenen Daten und ein Durchlauf in der Web-App (breit und schmal) belegen jede Anforderung; echte Belege werden nicht berührt.

## Kritische Anmerkungen

- Der Issue-Text war nicht lesbar; geprüft wurde nur gegen die in der Spec genannte Aufteilung (Belegquelle und Postfachsuche in #158/#159).
- Eine Regel blendet auch künftige Zahlungen ohne Beleg dauerhaft aus; nur „Aufheben“ holt sie zurück. Die Spec benennt das.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
