---
spec_file: docs/specs/fast/installierhilfe-konto-menue.md
spec_sha256: 9bc8a6ae26a30fdebbb133a44aa6d734dae71630c851e299f269a8cafe08aaec
spec_frozen_sha256: b3eb79cdfcdc98b2bd9e86208b0cb745264b066e455ee1ac297bbd664060a377
---

# PO-Briefing: installierhilfe-konto-menue

- **Spec:** docs/specs/fast/installierhilfe-konto-menue.md
- **Issue:** #316
- **Erstellt:** 2026-12-28

## Was gebaut wird

Im Konto-Menü steht „Als App installieren“, das die Installationsanleitung jederzeit wieder zeigt, auch am Rechner.

## Sichtbare Änderung

- **Heute:** Die Anleitung erscheint einmal je Gerät; wer sie wegtippt, findet sie nicht wieder. Am Rechner gibt es sie nie.
- **Danach:** Im Konto-Menü steht „Als App installieren“. Ein Tipp zeigt die Karte unten, am Mac in Safari mit dem Satz „Ablage, Zum Dock hinzufügen“.
- **Was wegfällt oder schlechter wird:** Nichts. „Was ist neu“ rutscht im Menü hinter den neuen Punkt. In der installierten App fehlt der Eintrag.

## Definition of Done

Im Menü erscheint „Als App installieren“ (nicht in der installierten App), zeigt je Gerät die passende Anleitung, und die Tests sind grün.

## Wie geprüft wird

Automatische Browsertests prüfen Reihenfolge, Gerätevarianten, Installieren-Knopf und Vorrang vor anderen Karten; echte Geräte werden nicht getestet.

## Kritische Anmerkungen

- Am Rechner gibt es nur Safari-am-Mac-Satz und einen allgemeinen Satz, nicht je einen pro Browser wie im Issue gesagt.
- Zusätzlich zur Anfrage: neuer Eintrag in „Was ist neu“ (Notiz 8) und Titel „BuHa als App installieren“ am Rechner.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
