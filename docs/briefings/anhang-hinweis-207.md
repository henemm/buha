---
spec_file: docs/specs/fast/anhang-hinweis.md
spec_sha256: c88ce30563cf545b1f83c030ff54d1e679c2cf7d03cf63406b26e221376b542d
spec_frozen_sha256: 7a08a939acdb36fd91238f7fee4a6be9d65f847c9dd7efd2184e1e03b877bec9
---

# PO-Briefing: anhang-hinweis-207

- **Spec:** docs/specs/fast/anhang-hinweis.md
- **Issue:** #207
- **Erstellt:** 2026-12-27

## Was gebaut wird

Zu offenen Anhängen macht der Dienst aus deinem Satz einen Vorschlag oder eine Rückfrage, ausgeführt erst nach Klick.

## Definition of Done

Ein lokaler Durchlauf mit erfundenem Anhang führt vom Hinweis zum übernommenen Vorschlag, und der neue Stand läuft auf dem Server.

## Wie geprüft wird

Tests mit nachgestelltem Claude belegen Regeln, Vorschläge, Fehlerfälle und Ausführung, nicht aber Claudes echte Trefferqualität oder die Bedienung.

## Kritische Anmerkungen

- Noch nichts in der App sichtbar: Hinweisfeld beim Anhang und Oberflächentest folgen erst mit #215.
- Übernehmen von „Zuordnen“ archiviert unumkehrbar und setzt den vollen Zahlungsbetrag an.
- Der bestehende Hinweis-Schalter gilt mit: Absender, Betreff und Zahlungsdaten zum Anhang gehen an Claude.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
