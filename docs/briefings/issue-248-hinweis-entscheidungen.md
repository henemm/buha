---
spec_file: docs/specs/fast/hinweis-entscheidungen.md
spec_sha256: 004271a5c107e4276f4f529229dab35643a793cb6c309a9d7cacc1fa4e6df7d6
spec_frozen_sha256: 031746ac228f480d48aff2d7fc14d8a16b1563180d7aadbf40d4901913f7b6ab
---

# PO-Briefing: issue-248-hinweis-entscheidungen

- **Spec:** docs/specs/fast/hinweis-entscheidungen.md
- **Issue:** #248
- **Erstellt:** 2026-12-27

## Was gebaut wird

„Kein Beleg nötig für alle“ gilt künftig für das ganze Gegenkonto, und Claude fragt bereits Entschiedenes im Hinweis-Gespräch nicht erneut.

## Sichtbare Änderung

- **Heute:** Die Regel „kein Beleg nötig“ hängt am Namen. Schreibt sich derselbe Gesellschafter anders, bleibt die Zahlung offen, und Claude fragt erneut.
- **Danach:** Mit Haken „für alle“ gilt die Regel für alle offenen und künftigen Zahlungen von und an dasselbe Konto, egal wie der Name geschrieben ist. Beispiel: „Erika Muster“ und „E. Muster“ vom selben Konto sind beide erledigt. Claude kennt Regeln und frühere Entscheidungen.
- **Was wegfällt oder schlechter wird:** Nichts. Ohne Kontonummer gilt die Regel weiter nur für den exakten Namen.

## Definition of Done

Nach „Übernehmen“ sind der Anlass und alle Zahlungen desselben Gegenkontos erledigt, neue Zahlungen dieses Kontos werden nicht offen, und Claude fragt nicht erneut.

## Wie geprüft wird

Tests mit erfundenen Namen und Konten belegen Regel, Übergabe, Claude-Eingabe und Klick; der Serverzustand wird nur in Worten belegt.

## Kritische Anmerkungen

- Das Ticket verlangt „alle gleichartigen Vorgänge“; die Spec umfasst nur dasselbe Konto bzw. denselben Namen, nicht andere Gegenparteien mit gleichem Zweck.
- Die Regel gilt für Zahlungen in beide Richtungen, also auch für Eingänge und Ausgaben desselben Kontos.
- Vorhandene Namensregeln werden nicht auf Konten umgeschrieben; Namensvarianten ohne Kontonummer bleiben offen.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
