---
spec_file: docs/specs/eingang/beleg-pruefen.md
spec_sha256: 9571e8f31881ff76715d63ebd8f881c38d2c3a78e05d5b6f802b9ea64e049878
spec_frozen_sha256: 7094cf394c3cb716926c3720a1ffdbd600f21268d3a1e9e9abdf047a0edff3c5
---

# PO-Briefing: beleg-an-buha-geben

- **Spec:** docs/specs/eingang/beleg-pruefen.md
- **Issue:** #252
- **Erstellt:** 2026-12-27

## Was gebaut wird

BuHa nimmt eine Datei ohne Vorwahl entgegen und sagt nur, was sie wäre, ohne etwas abzulegen.

## Definition of Done

Eine geprüfte Datei erhält eines von vier Urteilen (schon da, kein Beleg, passt zu Zahlung, Beleg ohne Zahlung), und nichts wurde verändert.

## Wie geprüft wird

Automatische Tests mit erfundenen Daten belegen Urteile, Reihenfolge und „schreibt nichts“; die Oberfläche und das Ablegen sind nicht Teil davon.

## Kritische Anmerkungen

- Der Ticket-Text (Issue) war nicht lesbar; geprüft wurde gegen die Analyse-Datei des Workflows.
- Ohne Oberfläche ist nichts sichtbar; Ablegen (#253) und Fenster (#254) folgen später.
- Die Abnahme-Instanz darf prüfen, da nichts geschrieben wird; Ablegen bleibt dort gesperrt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
