---
spec_file: docs/specs/fast/hinweis-selbst-suchen.md
spec_sha256: 4267d0830c7d55e7475c398e2dc8ac2a303da751d86d543eac955c46182f5cb7
spec_frozen_sha256: 359c6d888426b80863daca6ae8323dd26427401893e0687f4ffeb3e6d4384bd6
---

# PO-Briefing: hinweis-selbst-suchen

- **Spec:** docs/specs/fast/hinweis-selbst-suchen.md
- **Issue:** #247
- **Erstellt:** 2026-12-27

## Was gebaut wird

BuHa durchsucht für Claude Anhänge, Archiv und Postfach selbst, damit Claude im Hinweis-Gespräch nicht nachfragt und mehrere Adressen einen Vorschlag ergeben.

## Sichtbare Änderung

- **Heute:** Claude fragt nach Absenderadressen oder sagt, es könne nicht prüfen; bei zwei Adressen übernimmt der Vorschlag nur eine.
- **Danach:** Zu einem Hinweis findet Claude den Beleg als offenen oder weggelassenen Anhang, im Archiv oder im Postfach und schlägt die Zuordnung vor. Nennst du a@ und b@, enthält ein Vorschlag beide.
- **Was wegfällt oder schlechter wird:** Nichts Sichtbares. Alte Vorschläge mit einer Adresse bleiben übernehmbar.

## Definition of Done

Ein Hinweis zu einer Zahlung führt ohne Rückfrage zu einem Vorschlag aus Anhang oder Postfach, zwei Adressen ergeben einen Vorschlag, und der Dienst läuft auf dem Server.

## Wie geprüft wird

Automatische Tests mit erfundenen Daten und Attrappen belegen Suche, Vorschlag und Übernehmen; echte Postfach-Daten und Claudes Urteilsqualität werden nicht geprüft.

## Kritische Anmerkungen

- „Claude sucht selbst“ heißt hier: BuHa sucht, Claude urteilt; das deckt sich mit der Issue-Grenze und ADR-0029.
- Nur der Serverstart wird nachgewiesen (AC-9), kein automatischer Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
