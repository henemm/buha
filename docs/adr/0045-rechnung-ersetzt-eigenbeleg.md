# ADR-0045: Spätere Rechnung ersetzt den Eigenbeleg, gespeichert nur als Ergänzung

- **Status:** gilt; [ADR-0051](0051-ersetzen-zuruecknehmen-und-ohne-buchung-offen.md) gilt für Belege, die keine Eigenbelege sind
- **Datum:** 2026-12-29
- **Quelle:** Issue #383 (Epic #367); baut auf [ADR-0040](0040-eigenbeleg-aus-dem-hinweis.md) und [ADR-0041](0041-stimmt-nicht-nur-ergaenzend.md) auf
- **Entscheidung von:** Betreiber (28.12.2026: „Ja, die spätere Rechnung soll den Eigenbeleg ersetzen.“), Umsetzung Tech Lead

## Kontext

Ein Eigenbeleg liegt unveränderbar im Archiv. Kam die echte Rechnung zur selben Zahlung später doch noch, lagen beide im
Quartalspaket, und zu beiden gab es einen Buchungsvorschlag: Der Aufwand konnte doppelt gebucht werden. Archiv, Manifest und
vorhandene Zeilen in `zuordnung` dürfen sich nicht ändern (GoBD).

## Entscheidung

- **Wann:** Wird einer Zahlung, deren geltende Zuordnungen alle die Regel `eigenbeleg` tragen, eine Datei mit einer anderen
  Regel zugeordnet (von Hand, nachgereicht oder im täglichen Lauf), ersetzt diese Datei den Eigenbeleg. Trägt die Zahlung
  neben dem Eigenbeleg noch einen anderen Beleg, wird nichts ersetzt und nichts zugeordnet; ein zweiter Eigenbeleg ersetzt nie.
- **Wie:** in derselben Schreib-Transaktion wie die neue Zuordnung je Eigenbeleg zwei neue Zeilen in `einspruch` mit Grund
  `ersetzt`: die Marke am Eigenbeleg (ohne Zahlung, `gilt = 0`) und das gelöste Paar (Zahlung, Eigenbeleg, `gilt = 0`).
  Auslöser ist die neue Rechnung. Damit fehlt der Eigenbeleg wie jeder „Kein Beleg“ in Quartalspaket, Buchungsliste und
  Vorschlägen; er bleibt im Archiv und ist in der Belegansicht als ersetzt gekennzeichnet.
- **Täglicher Lauf:** Zahlungen nur mit Eigenbeleg gelten für die Zuordnungsregeln als offen, für die Deckung durch DATEV nicht.
- **Offener Anhang:** schlägt eine passende Zahlung mit Eigenbeleg nach den offenen Zahlungen vor, mit dem Hinweis, dass die
  Rechnung den Eigenbeleg ersetzt.
- **Keine Rücknahme über „Stimmt nicht“:** Eine Ersetzung ist keine Entscheidung „Stimmt nicht“ und geht über dessen
  Rücknahme nie zurück. Wird die Rechnung später gelöst, ist die Zahlung wieder offen; der Eigenbeleg kommt nicht zurück.
- **Schon übergeben:** Lag der Eigenbeleg schon in einem Paket, nennt die Anleitung des nächsten ihn als geändert („heute kein
  Beleg“), die Rechnung kommt als neuer Beleg dazu.

## Alternative

Nur ein Warnhinweis im Paket, beide Belege bleiben drin (vom Betreiber verworfen). Eine eigene Tabelle für Ersetzungen statt
`einspruch`: klarer getrennt, aber jeder Leser müsste sie zusätzlich beachten. Es kippt, wenn Ersetzungen zurücknehmbar werden
sollen; dann braucht es eine eigene Gegenzeile wie bei ADR-0041.

## Folgen

Löst die in [ADR-0040](0040-eigenbeleg-aus-dem-hinweis.md) unter „Folgen“ genannte Doppelbuchung (#383).
