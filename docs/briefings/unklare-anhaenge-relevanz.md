---
spec_file: docs/specs/eingang/unklare-anhaenge-relevanz.md
spec_sha256: 6ce674728170df83347d23b2dc48e2a9defe4d353ada4ffba63eca819086eee3
spec_frozen_sha256: cf129075a473894399b42c9279d116606ab6c1e3fbe14585726985c6a49a4f9d
---

# PO-Briefing: unklare-anhaenge-relevanz

- **Spec:** docs/specs/eingang/unklare-anhaenge-relevanz.md
- **Issue:** #163
- **Erstellt:** 2026-12-26

## Was gebaut wird

Claude prüft unklare Anhänge auf Buchhaltungsrelevanz und lässt offensichtlich Privates automatisch weg.

## Sichtbare Änderung

- **Heute:** Private Mails mit Fotos stehen unter „Offene Anhänge“ und müssen von Hand weggelassen werden.
- **Danach:** Eine Grußmail mit Foto erscheint nicht mehr offen, sondern unter „Weggelassene“ mit dem Vermerk „Automatisch weggelassen: private Weihnachtsgrüße“. Zweifelsfälle bleiben offen.
- **Was wegfällt oder schlechter wird:** Nichts. Weggelassenes bleibt zurückholbar, nichts wird gelöscht oder archiviert. Neu: Inhalte privater Anhänge gehen zur Prüfung an Claude.

## Definition of Done

Die private Grußmail fehlt unter „Offene Anhänge“, steht mit Begründung unter „Weggelassene“, die Rechnungsmail bleibt offen, und die Messung auf dem Server zeigt null fälschlich weggelassene Belege.

## Wie geprüft wird

Automatische Tests mit erfundenen Mails und nachgebildetem Claude belegen jede Anforderung; die echte Treffsicherheit zeigt erst die Messung auf dem Server.

## Kritische Anmerkungen

- Echte Treffsicherheit ist offline ungeprüft; bei Messwert über null bleibt die Funktion abgeschaltet.
- Inhalte privater Anhänge gehen an Claude; laut Spec ausdrücklicher Wunsch des Betreibers.
- Zusätzlich gebaut: Messbefehl und Ein/Aus-Schalter, von niemandem verlangt, aber risikomindernd.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
