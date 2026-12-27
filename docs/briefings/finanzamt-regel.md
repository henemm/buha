---
spec_file: docs/specs/fast/finanzamt-regel.md
spec_sha256: 738ef11f9639299b4407cc8999bb6596ff1adee56a9e023f0c934d12e9988e03
spec_frozen_sha256: 116bfb9a0a5d92ff55609c27a765afa333371d7e9587634090b8f0e08291d5d3
---

# PO-Briefing: finanzamt-regel

- **Spec:** docs/specs/fast/finanzamt-regel.md
- **Issue:** #203
- **Erstellt:** 2026-12-27

## Was gebaut wird

Zahlungen an Finanzbehörden gelten von selbst als „Kein Beleg nötig“, und der Betreiber kann diese Regel in der Web-App abschalten.

## Sichtbare Änderung

- **Heute:** Zahlungen ans Finanzamt stehen unter „Zahlungen ohne Beleg“, bis der Betreiber sie einzeln erledigt.
- **Danach:** Eine Zahlung an „Finanzamt Musterstadt“ fehlt dort. In der Gruppe „Regeln: Kein Beleg nötig“ steht die Zeile „Zahlungen an Finanzbehörden“ mit „Automatisch erkannt · 1 Zahlung“ und dem Knopf „Ausschalten“. Die Quartalsübergabe führt sie weiter mit Grund.
- **Was wegfällt oder schlechter wird:** Finanzamt-Zahlungen verschwinden aus den offenen Aufgaben (gewollt). Ausgeschaltet stehen sie wieder dort. Sonst nichts.

## Definition of Done

In der Web-App fehlen Finanzamt-Zahlungen unter den Aufgaben, die Regelzeile lässt sich aus- und einschalten, und das läuft auf dem Server.

## Wie geprüft wird

Automatische Tests mit erfundenen Daten decken Erkennung, Schalter und Oberfläche ab; die Wirkung auf dem echten Bestand wird nur manuell bewertet.

## Kritische Anmerkungen

- Die Prüfung auf dem Server (AC-13) hat keinen automatischen Test; sie ist manuelle Abnahme und steht nur als Bewertung im Issue.
- Auch Erstattungen vom Finanzamt (Eingänge) gelten automatisch als „Kein Beleg nötig“; das nennt das Ticket nicht ausdrücklich.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
