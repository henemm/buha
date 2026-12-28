---
spec_file: docs/specs/fast/bestaetigungsmail-als-beleg.md
spec_sha256: 224c2fc8ee5916893e0d354f01443f118e02103ed75c81209e54cd472d7cef6b
spec_frozen_sha256: cf3ed60c55ff9c999f1590f29c2b89975ec7a82f7ac76bf7d5f46e8942f670f8
---

# PO-Briefing: bestaetigungsmail-als-beleg

- **Spec:** docs/specs/fast/bestaetigungsmail-als-beleg.md
- **Issue:** #350
- **Erstellt:** 2026-12-28

## Was gebaut wird

Offene Zahlungen erhalten als Beleg die Bestätigungsmail eines selbst genannten Absenders, wenn Bestellnummer und Endbetrag passen.

## Definition of Done

Die Tests sind grün, die Lösung ist ausgeliefert, und der Morgenlauf auf dem Server deckt die betroffene Zahlung aus Fall 2.

## Wie geprüft wird

Unit-Tests mit erfundener Mail belegen Annahme und Ablehnung; ob die echte Zahlung gedeckt wird, zeigt erst die lesende Prüfung am Server.

## Kritische Anmerkungen

- Die Spec lockert vier Ablehngründe, Tests nennt sie nur gesamt; der Linkabruf-Fall hat keinen eigenen Test.
- Offene Zahlungen werden einmal komplett neu durchsucht; das erzeugt einmalig mehr Mail-Abfragen.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
