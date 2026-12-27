---
spec_file: docs/specs/fast/browser-je-lauf.md
spec_sha256: 3ba155d17db0983cad67c8af8c3f2716a84e0ac535819bf77aebc21d2ea5dce5
spec_frozen_sha256: 8c14dbaabbe5612c694ace3a6f7a48cb19a946e34ed7bb6bfc44146c538c45fd
---

# PO-Briefing: browser-je-lauf

- **Spec:** docs/specs/fast/browser-je-lauf.md
- **Issue:** #263
- **Erstellt:** 2026-12-27

## Was gebaut wird

Die Browser-Tests starten je Lauf nur noch einen Browser pro Browserart, statt einen je Test.

## Definition of Done

Die Abschlusszeile eines vollen Laufs zeigt je Browserart genau einen Start, und gesammelte wie bestandene Browser-Tests sind vorher und nachher gleich.

## Wie geprüft wird

Automatische Tests mit Browser-Attrappe prüfen die Verwaltung; echte Starts und Testzahlen werden nur am iMac und in der CI gezählt.

## Kritische Anmerkungen

- Die Zählung echter Browserstarts (AC-5, AC-6) hat keinen automatischen Test, nur manuelle Belege am iMac und in der CI.
- Zusätzlich ändert sich die Ereignisschleife für alle Tests des Projekts, nicht nur für Browser-Tests; die Spec benennt das als nötig.
- Ignore-Liste und Issue bleiben bis zur Nachmessung durch rennwienix/t5h bewusst bestehen.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
