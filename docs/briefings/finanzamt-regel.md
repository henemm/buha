---
spec_file: docs/specs/fast/finanzamt-regel.md
spec_sha256: 6a0c7f7283ea1cd5bdecef0c564ac72af5e094b9075d3a212ed436e38e6d5825
spec_frozen_sha256: 4bb1c3dc2a03831d8b05a70ccb8ead328f1042877c8fe1e1d3a6bc0aa2debd9c
---

# PO-Briefing: finanzamt-regel

- **Spec:** docs/specs/fast/finanzamt-regel.md
- **Issue:** #203
- **Erstellt:** 2026-12-27

## Was gebaut wird

Zahlungen an Finanzbehörden gelten automatisch als „Kein Beleg nötig“, verschwinden aus den Aufgaben und lassen sich in der Web-App ausschalten.

## Sichtbare Änderung

- **Heute:** Zahlungen ans Finanzamt stehen unter „Zahlungen ohne Beleg“, bis der Betreiber sie einzeln erledigt.
- **Danach:** Sie fehlen dort. In der Gruppe „Regeln: Kein Beleg nötig“ steht eine Zeile „Zahlungen an Finanzbehörden · Automatisch erkannt · 1 Zahlung“ mit Knopf „Ausschalten“. In der Quartalsübergabe stehen sie mit Grund „Zahlung ans Finanzamt“ oder „Erstattung vom Finanzamt“.
- **Was wegfällt oder schlechter wird:** Finanzamt-Zahlungen verschwinden aus der Aufgabenliste; solange die Regel an ist, prüft sie niemand mehr einzeln. Steuerberater bleiben unverändert.

## Definition of Done

Finanzamt-Zahlungen verschwinden auf dem Server aus den Aufgaben, die Regelzeile ist sichtbar und schaltbar, und im echten Bestand gibt es keine Fehlgriffe.

## Wie geprüft wird

Automatische Tests mit erfundenen Daten decken Erkennung, Schalter und Oberfläche ab; die Prüfung am echten Bestand erfolgt nur manuell auf dem Server.

## Kritische Anmerkungen

- Spec ergänzt Erstattungen vom Finanzamt (Eingänge) als eigenen Grund; das steht nicht ausdrücklich im Ticket, ist aber naheliegend.
- Die Prüfung auf Fehlgriffe im echten Bestand (AC-13) hat keinen automatischen Test, nur manuelle Abnahme.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
