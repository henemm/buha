---
spec_file: docs/specs/fast/gegenkonto-aufteilen-oberflaeche.md
spec_sha256: ebd8039f76d95bfe5f33a56d41de26607991772b824b725e6b59151030c456ea
spec_frozen_sha256: 78a597396d08e6a447d18d5326eb5c3cc3b68ed8c7f7204dc640668b21848342
---

# PO-Briefing: gegenkonto-aufteilen-8

- **Spec:** docs/specs/fast/gegenkonto-aufteilen-oberflaeche.md
- **Issue:** #8
- **Erstellt:** 2026-12-24

## Was gebaut wird

Beim Prüfen eines Belegs lässt sich der Betrag über einen Link unter dem Konto auf mehrere Konten aufteilen.

## Sichtbare Änderung

- **Heute:** Die Prüfansicht zeigt ein Konto, den Regel-Hinweis und „Stimmt so“; aufteilen geht nur nach Steuer.
- **Danach:** Unter dem Konto steht „Auf mehrere Konten aufteilen“. Bei 119,00 € gehen 80,00 € auf ein Konto, 39,00 € auf ein anderes; „Stimmt so“ wird erst bei Restbetrag 0,00 € aktiv.
- **Was wegfällt oder schlechter wird:** Nichts. Nur bei geöffnetem Aufteilen-Kasten sind Konto-Zeile, Steuer-Zeile und Regel-Hinweis ausgeblendet; es entsteht keine Regel.

## Definition of Done

Ein erfundener Beleg lässt sich in der Prüfansicht auf zwei Konten aufteilen und erscheint im Paket als zwei Zeilen.

## Wie geprüft wird

Automatische Browser-Tests für alle sechs Kriterien; das Paket mit zwei Zeilen prüft nur der manuelle Schritt.

## Kritische Anmerkungen

- Der Issue-Text war nicht abrufbar; geprüft nur gegen Titel und den in der Spec zitierten Entwurf A.
- Belege mit mehreren Steuersätzen oder ohne Betrag bekommen keinen Aufteilen-Link.
- Die Tests stehen nur als eine Sammelzeile, nicht je Kriterium.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
