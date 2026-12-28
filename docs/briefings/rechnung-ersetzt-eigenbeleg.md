# PO-Briefing: rechnung-ersetzt-eigenbeleg

- **Spec:** docs/specs/fast/rechnung-ersetzt-eigenbeleg.md
- **Issue:** #383
- **Erstellt:** 2026-12-29

## Was gebaut wird

Kommt die echte Rechnung zu einer Zahlung mit Eigenbeleg nachträglich, ersetzt sie den Eigenbeleg, und nichts wird doppelt gebucht.

## Sichtbare Änderung

- **Heute:** Eigenbeleg und spätere Rechnung liegen beide im Quartalspaket, jeweils mit Buchungsvorschlag; der Aufwand kann doppelt gebucht werden.
- **Danach:** Ordnet man die Rechnung der Zahlung zu, fehlt der Eigenbeleg in Paket und Buchungsliste. Die Belegansicht zeigt „Ersetzt durch rechnung-118.pdf, am 05.01.“. Am offenen Anhang steht „Belegt mit Eigenbeleg …“ und „→ zuordnen, die Rechnung ersetzt ihn“.
- **Was wegfällt oder schlechter wird:** Der Eigenbeleg verschwindet aus Paket und Buchungsliste, bleibt aber im Archiv; die Anzeige „Kein Beleg“ wird für ihn durch „Ersetzt durch“ ersetzt.

## Definition of Done

Nach dem Zuordnen einer späteren Rechnung fehlt der Eigenbeleg in Paket und Buchungsliste, die Belegansicht nennt die Rechnung, und das Archiv bleibt unverändert.

## Wie geprüft wird

Automatische Tests und ein Browsertest mit erfundenen Daten decken alle sieben Kriterien ab; ein Durchlauf im lokalen Dienst zeigt es zusätzlich im Bild.

## Kritische Anmerkungen

- Wird die Rechnung später mit „Stimmt nicht“ gelöst, kommt der Eigenbeleg nicht zurück; die Zahlung ist wieder offen.
- Schon übergebener Eigenbeleg: Das alte Paket bleibt unverändert, die nächste Nachlieferung nennt ihn als „kein Beleg“.
- Das Issue selbst war nicht lesbar; geprüft gegen die in Spec und ADR zitierte Entscheidung vom 28.12.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
