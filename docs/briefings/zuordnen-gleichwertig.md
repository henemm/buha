---
spec_file: docs/specs/fast/zuordnen-gleichwertig.md
spec_sha256: a707d8845c746d93bbfc5f28b02af994366bb53380be616bba5b9b641cb48b15
spec_frozen_sha256: a48cc1fd7f03ede0af0f2656bbacc5307c9205a5da495de965bd6490965c3f9d
---

# PO-Briefing: zuordnen-gleichwertig

- **Spec:** docs/specs/fast/zuordnen-gleichwertig.md
- **Issue:** #75
- **Erstellt:** 2026-12-25

## Was gebaut wird

Spät ausgestellte Fremdwährungs-Rechnungen gleichen Betrags finden ihre früheren Kartenzahlungen, auch wenn mehrere gleich aussehen.

## Sichtbare Änderung

- **Heute:** Zwei Dollar-Rechnungen mit gleichem Betrag und Datum, Wochen nach zwei Kartenzahlungen ausgestellt, bleiben offen.
- **Danach:** Beide werden paarweise zugeordnet, nach Datum geordnet. Die Paare sind austauschbar, weil die Rechnungen gleichwertig sind.
- **Was wegfällt oder schlechter wird:** Nichts. Bei ungleicher Anzahl, weiteren Kandidaten oder verschiedenen Beträgen bleibt weiterhin alles offen.

## Definition of Done

Der Fall aus Ticket #51 ist im Gesamtdurchlauf auf dem Server zugeordnet, und die Trefferquote sinkt nicht.

## Wie geprüft wird

Automatische Tests mit erfundenen Beispielen decken Paar, Ausnahmen und Altverhalten ab; der Servertest mit echten Daten ist nur manuell.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
