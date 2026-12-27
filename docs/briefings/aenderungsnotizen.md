---
spec_file: docs/specs/fast/aenderungsnotizen.md
spec_sha256: 5cf9d4699436cca1f9d1846c5f48f0388bca48dc62d62ff43904902816b6b58e
spec_frozen_sha256: d5a33ef9284e63b8c6a9075661201ce523bd8fcd58f03cfd66ef37b69fbfd4e2
---

# PO-Briefing: aenderungsnotizen

- **Spec:** docs/specs/fast/aenderungsnotizen.md
- **Issue:** #238
- **Erstellt:** 2026-12-27

## Was gebaut wird

Der Hinweis „Neue Version verfügbar“ nennt, was neu ist, und nach dem Aktualisieren zeigt BuHa es einmal.

## Sichtbare Änderung

- **Heute:** Die Karte unten sagt nur „Neue Version verfügbar“ und das Versionswort. Was die Version bringt, steht nirgends.
- **Danach:** Unter dem Versionswort steht ein Satz, etwa „Bei einer neuen Version siehst du jetzt, was neu ist.“ „Mehr erfahren“ klappt die Einzelheiten in der Karte auf. Wurden mehrere Versionen verpasst, steht dort „3 Aktualisierungen auf einmal:“ mit bis zu vier Sätzen. Nach dem Aktualisieren erscheint einmal „Aktualisiert“ mit dem, was dieses Gerät noch nicht gesehen hat; „OK“ schließt sie.
- **Was wegfällt oder schlechter wird:** Nichts. Künftig braucht jede Änderung an der App eine neue Notiz, sonst schlägt ein Test fehl.

## Definition of Done

Bei wartender Version zeigt die Karte Satz und „Mehr erfahren“, nach dem Aktualisieren erscheint genau einmal „Aktualisiert“, und der Notiz-Test ist grün.

## Wie geprüft wird

Automatische Tests mit erfundenen Notizen prüfen Katalog, Karten, Merker und die Liste aller Versionen; die echte Auslieferung wird nachgelagert belegt.

## Kritische Anmerkungen

- Browsertests laufen nicht am MacBook, nur in CI.
- Das Konto-Menü (#266) ist ausdrücklich nicht dabei; nur die Liste aller Versionen wird vorbereitet.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
