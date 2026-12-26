---
spec_file: docs/specs/eingang/beleg-recherche-datev.md
spec_sha256: 4b47001d6424b977000c3ab5a2c1a5908f7763661be8cd727f9c6675a3573e21
spec_frozen_sha256: 96dcd83abc575cdb8786b6802464c1a9fccfb7073f366f2050ad1b0b1ae12151
---

# PO-Briefing: datev-kandidaten

- **Spec:** docs/specs/eingang/beleg-recherche-datev.md
- **Issue:** #176
- **Erstellt:** 2026-12-27

## Was gebaut wird

Die Belegrecherche findet auch Belege, die schon bei DATEV liegen, und meldet sie als Vorschlag „Beleg liegt bei DATEV“.

## Definition of Done

Zu einer offenen Zahlung erscheint ein gespeicherter DATEV-Vorschlag, nichts wird archiviert oder zugeordnet, und die neue Messung mit DATEV-Paaren liegt vor.

## Wie geprüft wird

Automatische Tests mit erfundenen Daten belegen Fund, Ausschlüsse und Messung; Ergebnisse am echten Bestand zeigt erst die spätere Servermessung.

## Kritische Anmerkungen

- Scans ohne lesbaren Text werden nie Kandidat; das kann die Trefferzahl bei DATEV-Belegen spürbar senken.
- Anzeige und Bestätigen fehlen noch (#198), Einschalten folgt in #178; bis dahin sieht der PO keine Funde.
- Nicht im Ticket: höchstens vier DATEV-Kandidaten je Zahlung, nur bei Betrag, Nummer oder Aussteller; Tagesabstand allein reicht nicht.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
