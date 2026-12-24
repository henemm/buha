---
spec_file: docs/specs/fast/hinweisfeld-pruefansicht.md
spec_sha256: c0577ca59176b0f28afff3072e8a0aa8de828bb512cb1ea608c11c76199302a5
spec_frozen_sha256: c0f3bc8c27059bb9b8f6d665de828c5d12a54261e5d6e94f063e9cfc8a20f1d1
---

# PO-Briefing: hinweisfeld-pruefansicht

- **Spec:** docs/specs/fast/hinweisfeld-pruefansicht.md
- **Issue:** #15
- **Erstellt:** 2026-12-24

## Was gebaut wird

Die Prüfansicht bekommt ein Hinweisfeld: Stichwort tippen, BuHa trägt Konto und Steuer ein und bestätigt es mit Haken.

## Sichtbare Änderung

- **Heute:** Konto und Steuer werden in der Prüfansicht nur von Hand gewählt.
- **Danach:** Unter der Steuer steht ein Feld „Hinweis“. Wer „Software“ tippt und kurz pausiert, sieht Konto und Steuer oben gesetzt, darunter einen Haken mit dem Ergebnis. Ein Übernehmen-Knopf fehlt bewusst.
- **Was wegfällt oder schlechter wird:** Nichts. Bei mehreren Steuersätzen oder beim Aufteilen auf Konten ist das Feld ausgeblendet.

## Definition of Done

Im Browser mit erfundenen Daten setzt ein Stichwort Konto und Steuer, und bei unklarem oder fehlendem Treffer bleibt alles unverändert.

## Wie geprüft wird

Automatische Browser-Tests und ein Durchlauf mit erfundenen Daten prüfen die Oberfläche; die Deutung selbst gehört zum bereits fertigen Backend.

## Kritische Anmerkungen

- Der Issue-Text war nicht abrufbar; geprüft wurde nur gegen die genannte PO-Entscheidung Variante A, sie ist vollständig umgesetzt.
- Die Spec nennt 8 Kriterien, aber 11 Tests; welcher Test welches Kriterium abdeckt, steht nicht dabei.
- „Kurz pausiert“ und der Haken-Text bei nur einem Konto sind nicht genau festgelegt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
