# PO-Briefing: gesamtpruefung-datev

- **Spec:** docs/specs/datev/gesamtpruefung.md
- **Issue:** #51
- **Erstellt:** 2026-12-25

## Was gebaut wird

Ein Befehl auf dem Server prüft alle BuHa-Schritte gegen die Buchungen des Steuerbüros.

## Sichtbare Änderung

- **Heute:** Es gibt keinen gemeinsamen Durchlauf über alle Schritte.
- **Danach:** Ein Befehl zeigt je Schritt und Sonderfall nur das Urteil, etwa „Zuordnen: erreicht“. Einzelheiten stehen in einem Bericht auf dem Server.
- **Was wegfällt oder schlechter wird:** Nichts.

## Definition of Done

Das Ticket nennt je Schritt das Urteil ohne Zahlen, und jede Fehlerursache hat eine eigene Folgeaufgabe.

## Wie geprüft wird

Tests mit erfundenen Daten prüfen das Messen selbst; wie gut BuHa ist, zeigt erst der Lauf am echten Bestand.

## Kritische Anmerkungen

- Ticket war nicht lesbar; geprüft wurde nur gegen die Wiedergabe des Auftrags in der Spec.
- Zielwerte setzt die Spec: Zuordnen mindestens 98 Prozent richtig, die übrigen Schritte 95 Prozent.
- Nicht alle Barbelege werden verglichen; privat Bezahltes erscheint nur gesondert, wenn BuHa es selbst erkennt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
