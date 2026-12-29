# ADR-0037: Archivieren und Zuordnen einer Mail mit Rechnungslink nur mit der Rechnung aus dem Link

- **Status:** gilt
- **Datum:** 2026-12-27
- **Quelle:** Issue #249 (Teil von #152, Folge von #235), Spec `docs/specs/fast/link-fall-zuordnen.md`;
  baut auf [ADR-0034](0034-rechnung-per-link-laden.md) auf
- **Entscheidung von:** Tech Lead

## Kontext

Seit #235 lädt der tägliche Lauf die Rechnung hinter einem Rechnungslink. Was offen bleibt („Rechnung per Link, nicht
geladen“, „Rechnung nur im Kundenportal“ …), legten Archivieren und Zuordnen bisher unverändert ins Archiv: nur die
`.eml`, die Rechnung fehlte dem Steuerbüro, und der Zahlung gehörte die Mail statt der Rechnung.

## Entscheidung

- **Link-Fall:** ein Fund mit Teil `mail`, dessen Text einen Rechnungslink nach `erkennung.rechnungslinks` enthält.
  Anhänge und Mails ohne Rechnungslink laufen wie bisher, ohne Abruf.
- **Archivieren** (Knopf, `belege entscheiden --nimm`, Konnektor) und **Zuordnen** (Knopf, Hinweis-Vorschläge,
  Postfach-Fund) laden die Rechnung mit derselben Regel wie der tägliche Lauf (`gmail.mit_link`) und legen erst die
  Datei (`<mail_id>/link`), dann die Mail (`<mail_id>/mail`) ab. Beim Zuordnen gehört der Zahlung die Prüfsumme der
  Datei; der Abruf läuft in der Sperre des Laufs, aber vor der Schreib-Transaktion der Datenbank.
- **Keine Rechnung ladbar:** ablehnen mit 422, Fehlerwort `link` und dem Grund aus #235; nichts wird archiviert oder
  zugeordnet, die Mail bleibt offen. Das Archiv ist unveränderbar, eine allein archivierte Mail wäre genau der Fehler;
  die Rechnung kann der Nutzer selbst an der Zahlung nachreichen (#85).
- **Ausnahme:** trägt die Mail selbst Betrag und Nummer, ist sie selbst ein Beleg und kommt bei gescheitertem Abruf wie
  bisher allein ins Archiv. Als Nummer zählt auch „Receipt #…“ mit Belegwort im Betreff wie in der Erkennung (#358;
  Nachtrag #425, 2026-12-29: Quittungen von Zahlungsdiensten, deren Link abgelaufen ist).

## Alternative

Bei gescheitertem Abruf die Mail allein archivieren: verworfen, weil das Archiv dann dauerhaft einen Beleg ohne
Rechnung hält. Ein Sprachmodell entscheiden lassen: nicht nötig, dieselben Regeln tragen schon im täglichen Lauf.

## Folgen

Link-Mails lassen sich nicht mehr allein archivieren, außer sie tragen Betrag und Nummer. Die Web-App und der
Konnektor zeigen den Grund der Ablehnung. Schon archivierte Mails ohne Rechnung repariert #278.
