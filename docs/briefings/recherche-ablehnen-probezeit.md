---
spec_file: docs/specs/fast/recherche-ablehnen.md
spec_sha256: 98318c953f7070371867120bf9dcd6dfc6c4e40f040d2048cfd8bf86b826806c
spec_frozen_sha256: 7074db0d8c239cb9485fdd742ec5c2411cddbe56d581af771f9d15585f4db83f
---

# PO-Briefing: recherche-ablehnen-probezeit

- **Spec:** docs/specs/fast/recherche-ablehnen.md
- **Issue:** #179
- **Erstellt:** 2026-12-27

## Was gebaut wird

Vorschläge der Belegrecherche lassen sich ablehnen, kommen nicht wieder, und abgelehnte sichere Vorschläge werden gezählt.

## Sichtbare Änderung

- **Heute:** Im Kasten „Passt einer dieser Belege?“ kann man einen Fund nur zuordnen oder ignorieren.
- **Danach:** Neben „Zuordnen“ steht „Ablehnen“. Beispiel: Ein abgelehnter Fund zu „Musterhandel GmbH“ verschwindet und bleibt auch nach dem Neuladen weg, bis die Recherche mit geänderten Kandidaten neu fragt.
- **Was wegfällt oder schlechter wird:** Nichts. Nur der abgelehnte Fund verschwindet; Zahlung und Regel-Vorschläge bleiben.

## Definition of Done

Ablehnen funktioniert im Browser mit erfundenen Daten, abgelehnte Funde bleiben weg, und der Zählbefehl nennt abgelehnte Funde je Stufe.

## Wie geprüft wird

Automatische Tests mit erfundenen Daten belegen Ablehnen, Wiederkehr und Zählung; die Auswertung nach zwei Wochen Probezeit ist nicht getestet.

## Kritische Anmerkungen

- Nur „sichere“ und „mittlere“ Funde sind ablehnbar; schwache Hinweise nicht, obwohl das Ticket „jeden Vorschlag“ nennt.
- Die Probezeit selbst ist kein Code; Beginn und Auswertung (AC-8) folgen erst nach dem Einschalten, #179 bleibt bis dahin offen.
- AC-6 nennt für „mittel“ nur „1 von …“; die erwartete Gesamtzahl ist offen.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
