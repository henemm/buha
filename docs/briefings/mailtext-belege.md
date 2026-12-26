---
spec_file: docs/specs/fast/mailtext-belege.md
spec_sha256: 06f264866458402e9ff3faa2e4e2816c8d15637d17b2fdca73d466a6e86d04f3
spec_frozen_sha256: e2b574f0933b17957cc5500c9bcb8eb9e4cfed309889444fdf170be3fbd7184f
---

# PO-Briefing: mailtext-belege

- **Spec:** docs/specs/fast/mailtext-belege.md
- **Issue:** #154
- **Erstellt:** 2026-12-26

## Was gebaut wird

Rechnungen, die nur im Mailtext stehen, werden als Mail-Datei ins Belegarchiv übernommen; unsichere Mails kommen in die Merkliste.

## Sichtbare Änderung

- **Heute:** Mails ohne Anhang werden nie geholt; eine Rechnung nur im Mailtext fehlt im Archiv.
- **Danach:** Eine Mail „Ihre Rechnung Nr. 12345“ mit Betrag 19,99 € erscheint als Beleg (Mail-Datei zum Herunterladen). Unklare Mails stehen mit Grund in der Merkliste.
- **Was wegfällt oder schlechter wird:** Nichts. Die Mail lässt sich vorerst nur herunterladen, nicht in der Anzeige ansehen.

## Definition of Done

Eine erfundene Rechnungsmail ohne Anhang wird im Probelauf als Beleg archiviert und ist in der Web-App sichtbar, ohne Doppelung bei Wiederholung.

## Wie geprüft wird

Automatische Tests mit erfundenen Mails; nicht belegt ist die Trefferquote bei echten Mails.

## Kritische Anmerkungen

- Rechnungen hinter Links sind bewusst ausgeklammert (Folge-Issue); Ursprungstext von #154 war nicht lesbar, Abgleich nur über den Auftrag.
- Trefferquote nur an erfundenem Satz gemessen; echte Mails können anders aussehen.
- Definition of Done verlangt Sichtbarkeit in der Web-App, der Scope schliesst die Mailanzeige aus; gemeint ist wohl nur der Download.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
