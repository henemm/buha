---
spec_file: docs/specs/fast/hinweistext-beim-pruefen.md
spec_sha256: b7b742ffdbfe8027b96f44d6099d9f2f025df0fbf30778be4cd5fb599eb491b0
spec_frozen_sha256: 231cd0d5c94a29af0163878c58398ddfe97f202911ff97565e16b335b88881a5
---

# PO-Briefing: hinweistext-beim-pruefen

- **Spec:** docs/specs/fast/hinweistext-beim-pruefen.md
- **Issue:** #15
- **Erstellt:** 2026-12-24

## Was gebaut wird

BuHa deutet einen kurzen Hinweis wie „Software“ nach festen Regeln als Konto und Steuerschlüssel und merkt ihn sich.

## Definition of Done

Ein erfundener Beleg lässt sich über den Dienst mit Hinweis deuten und entscheiden, und der nächste Beleg desselben Ausstellers kommt mit diesem Konto.

## Wie geprüft wird

Automatische Tests belegen alle acht Kriterien; das Eingabefeld in der Prüfansicht und die Messung gegen das Sprachmodell sind nicht Teil der Tests.

## Kritische Anmerkungen

- Das Hinweisfeld in der Prüfansicht fehlt noch; es kommt erst in Auslieferung 2 nach Entwurf, Ticket bleibt offen.
- Die Messung nutzt Buchungstexte als Ersatz für echte Eingaben; Modellvergleich nur auf dem Server, Quote kommt ins ADR, nicht ins Ticket.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
