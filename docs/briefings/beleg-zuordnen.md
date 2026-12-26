---
spec_file: docs/specs/fast/beleg-zuordnen.md
spec_sha256: 584b3ed6384f718ed5e5d9a9995823df78b430d89e69a869c939d90300434e0a
spec_frozen_sha256: b93f10b7003a0a16701972ee172d21788f589cee93c19d72b84be28558a16046
---

# PO-Briefing: beleg-zuordnen

- **Spec:** docs/specs/fast/beleg-zuordnen.md
- **Issue:** #167
- **Erstellt:** 2026-12-26

## Was gebaut wird

Bei einer Zahlung ohne Beleg schlägt BuHa bis zu drei passende vorhandene Belege vor, die ein Klick zuordnet.

## Sichtbare Änderung

- **Heute:** Eine Zahlung ohne Beleg lässt sich nur durch Hochladen einer Datei oder „Kein Beleg nötig“ erledigen.
- **Danach:** Über „Beleg nachreichen“ erscheint der Kasten „Passt einer dieser Belege?“ mit bis zu drei Vorschlägen (Betrag, Datum, Absender, Herkunft) und je einem Knopf „Zuordnen“. Ein Klick erledigt die Zahlung; ein offener Anhang kommt unverändert ins Archiv.
- **Was wegfällt oder schlechter wird:** Nichts. „Beleg nachreichen“, „Kein Beleg nötig“ und die Entscheidungen offener Anhänge bleiben wie bisher.

## Definition of Done

In der Web-App verschwindet die Zahlung nach „Zuordnen“, die Datei liegt unverändert im Archiv, und die Leiste meldet „Beleg zugeordnet“.

## Wie geprüft wird

Automatische Tests mit erfundenen Daten und lokalem Archiv decken Vorschläge, Zuordnen, Fehlerfälle und die Oberfläche ab; echte Belege werden nicht getestet.

## Kritische Anmerkungen

- Das Issue selbst war nicht lesbar; geprüft wurde nur gegen Spec und ADR-0024, nicht gegen den Ticket-Wortlaut.
- Suche (#170) und Zuordnen vom offenen Anhang aus (#171) sind bewusst ausgelagert; heute nur Vorschläge, keine freie Suche.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
