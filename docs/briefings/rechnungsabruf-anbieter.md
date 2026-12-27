# PO-Briefing: rechnungsabruf-anbieter

- **Spec:** docs/specs/fast/rechnungsabruf-anbieter.md
- **Issue:** #243
- **Erstellt:** 2026-12-27

## Was gebaut wird

GitHub-Quittungen kommen per eng begrenztem Filter ins Belegpostfach, die drei fehlenden werden nachgeholt, eine Anleitung nennt Abrufwege.

## Sichtbare Änderung

- **Heute:** Drei GitHub-Abbuchungen (Oktober bis Dezember 2026) stehen ohne Beleg da, weil GitHub die Quittung nur ans private Postfach schickt.
- **Danach:** Ein Filter im privaten Postfach leitet nur Mails von noreply@github.com mit „Payment Receipt“ im Betreff ans Belegpostfach weiter. Die drei Zahlungen bekommen ihren Beleg; jede Monatsquittung wird archiviert und zugeordnet.
- **Was wegfällt oder schlechter wird:** Nichts. Das private Postfach bekommt aber diesen einen Filter, sonst wird dort nichts gelesen oder geändert.

## Definition of Done

Die drei GitHub-Zahlungen Oktober bis Dezember 2026 haben ihren Beleg, und die Quittung von Anfang Januar 2027 kommt automatisch an.

## Wie geprüft wird

Tests mit erfundenen Daten sichern Empfang, Auslesen und Zuordnung; ob GitHub wirklich weiterleitet, zeigt erst die nächste Quittung.

## Kritische Anmerkungen

- Statt Zusatzempfänger (bei persönlichem Konto nicht möglich) nun Weiterleitungsfilter; Ausnahme von „keine Weiterleitung“ ist vom PO entschieden.
- Zwei Kriterien (Empfang, drei Belege) sind nur manuell auf dem Server nachweisbar, nicht automatisch getestet.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
