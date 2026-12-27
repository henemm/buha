---
spec_file: docs/specs/fast/imap-firmenpostfach.md
spec_sha256: bacb0c8f17aa37a8b3f3333577aa473355460614e9df6cb664fbd16f8a23a5fb
spec_frozen_sha256: 56f1728e79ec714990e13ffc37300156b3bb5fe68a99853b63213e1662c2a285
---

# PO-Briefing: imap-firmenpostfach

- **Spec:** docs/specs/fast/imap-firmenpostfach.md
- **Issue:** #255
- **Erstellt:** 2026-12-27

## Was gebaut wird

Der tägliche Lauf liest zusätzlich das Firmenpostfach, nur lesend, und legt Belege wie bei Gmail ab.

## Definition of Done

Neue und bestehende Tests sind grün, Doku liegt vor, Folge-Ticket #260 existiert; auf dem Server bleibt der Abruf noch ausgeschaltet.

## Wie geprüft wird

Automatische Tests mit einem Attrappen-Postfach belegen alle elf Kriterien; den echten Mailserver prüfen sie nicht.

## Kritische Anmerkungen

- Archivieren/Weglassen aus Aufgaben folgt erst mit #260; bis dahin bleibt der Abruf ausgeschaltet (Tech-Lead-Zuschnitt, von Ihnen delegiert).
- Der echte Mailserver wird erst mit #260 angebunden; Fehler im Zusammenspiel zeigen sich erst dann.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
