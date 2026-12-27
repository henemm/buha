---
spec_file: docs/specs/eingang/beleg-recherche-datev.md
spec_sha256: c0ff8ae564f65d84d2b1734cbaebf887bb8730ff0da54557fe62891b5e75c389
spec_frozen_sha256: 317b348af0aea18079ad67178cdbecb18752d034ee0250cae3e7f915869914cb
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
