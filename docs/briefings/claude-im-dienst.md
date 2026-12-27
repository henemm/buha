---
spec_file: docs/specs/fast/claude-im-dienst.md
spec_sha256: 478b99d4772715366f28067977b74a5555f0269d00cd1be03e6f5e4a2c6ef99e
spec_frozen_sha256: 02402c60124ee73cffcf308a24082bbcbeda18267ea87c24547c95bd30f35d2f
---

# PO-Briefing: claude-im-dienst

- **Spec:** docs/specs/fast/claude-im-dienst.md
- **Issue:** #222
- **Erstellt:** 2026-12-27

## Was gebaut wird

Der geschützte BuHa-Dienst kann Claude mit einer eigenen schmalen Anmeldung nutzen, damit Hinweise gedeutet werden.

## Sichtbare Änderung

- **Heute:** Ein Hinweis ohne Regeltreffer erscheint als „Nicht gedeutet“, weil Claude im Dienst nicht läuft.
- **Danach:** Derselbe Hinweis bekommt nach dem Einschalten einen Vorschlag oder eine Rückfrage.
- **Was wegfällt oder schlechter wird:** Nichts fällt weg. Der Dienst darf mehr Speicher belegen (1 statt 0,3 Gigabyte), und ein langlebiges Token liegt in einer geschützten Datei auf dem Server.

## Definition of Done

Auf dem Server antwortet Claude im Dienst, und ein erfundener Hinweis ohne Regeltreffer erhält Vorschlag oder Rückfrage statt „Nicht gedeutet“.

## Wie geprüft wird

Automatische Tests prüfen Dienstdatei und Anmeldeskript; das Laufen im Dienst und das Einschalten werden nur manuell auf dem Server nachgewiesen.

## Kritische Anmerkungen

- Die Kernfunktion (Claude läuft im Dienst, Hinweis wird gedeutet) hat keinen automatischen Test, nur Nachweis nach Auslieferung.
- Das Token hängt an einem Konto; Rückbau steht in der Doku (Token entfernen, Schalter aus).

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
