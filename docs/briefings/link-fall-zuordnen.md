---
spec_file: docs/specs/fast/link-fall-zuordnen.md
spec_sha256: 5ff9f06ef362d12e36d4b8a94e21d74e55b8032f24797be3114479b64bd1fe4a
spec_frozen_sha256: 49bf0b680f0d897ebe9efc0630ab31a4fbda01c85f8afead124b6383307686eb
---

# PO-Briefing: link-fall-zuordnen

- **Spec:** docs/specs/fast/link-fall-zuordnen.md
- **Issue:** #249
- **Erstellt:** 2026-12-27

## Was gebaut wird

Beim Archivieren oder Zuordnen einer Mail mit Rechnungslink lädt BuHa zuerst die Rechnung und archiviert sie mit der Mail.

## Sichtbare Änderung

- **Heute:** Archivieren oder Zuordnen legt nur die Mail ab. Die Rechnung hinter dem Link fehlt dem Steuerbüro.
- **Danach:** Rechnung und Mail werden archiviert, bei Zuordnung gehört die Rechnung zur Zahlung. Lässt sie sich nicht laden, erscheint: „Die Rechnung hinter dem Link ließ sich nicht laden: Rechnung nur im Kundenportal. Die Mail bleibt offen …“
- **Was wegfällt oder schlechter wird:** Link-Mails lassen sich nicht mehr allein archivieren, außer die Mail trägt selbst Betrag und Nummer.

## Definition of Done

Ein Link-Fall landet mit Rechnung im Archiv oder wird mit genauem Grund abgelehnt, und die Mail bleibt dann offen.

## Wie geprüft wird

Automatische Tests mit erfundenen Mails und Fake-Abruf prüfen alle elf Kriterien; echte Rechnungsportale werden nicht getestet.

## Kritische Anmerkungen

- Ablehnen statt Mail allein archivieren: vom Ticket der Analyse überlassen, hier mit Begründung entschieden.
- Ausnahme „Mail trägt Betrag und Nummer“ steht nicht im Ticket, folgt aber dem Gedanken „Mail allein“.
- Reparatur schon archivierter Mails fehlt hier bewusst, sie liegt in #278.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
