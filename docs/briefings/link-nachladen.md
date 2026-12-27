---
spec_file: docs/specs/fast/link-nachladen.md
spec_sha256: b2e60b8a6b877d6704d8e1f92d3fa0192921eb2ff8da53dc284fafc3b0b020d8
spec_frozen_sha256: 8982dfe917a65109c1327a31babc00f370b63e82c6fdb6917ff95cc900552928
---

# PO-Briefing: link-nachladen

- **Spec:** docs/specs/fast/link-nachladen.md
- **Issue:** #278
- **Erstellt:** 2026-12-27

## Was gebaut wird

Ein einmaliger Befehl holt fehlende Rechnungen hinter Links alter, archivierter Mails nach und hängt sie an dieselbe Zahlung.

## Definition of Done

Auf dem Server läuft erst eine Probe, dann der echte Lauf; ein zweiter Lauf ändert nichts, und das Ergebnis steht in Worten im Issue.

## Wie geprüft wird

Tests mit erfundenen Mails und Zahlungen decken alle zehn Kriterien ab; der echte Server-Lauf mit echten Daten ist damit nicht nachgewiesen.

## Kritische Anmerkungen

- Zusätzlich zur Anfrage gibt es eine Probe-Option ohne Schreiben; sie dient nur der Sicherheit.
- Ist die Datei schon einer anderen Zahlung zugeordnet, wird sie nur gemeldet, nicht zugeordnet.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
