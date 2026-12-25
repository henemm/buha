# PO-Briefing: gesamtpruefung-datev

- **Spec:** docs/specs/datev/gesamtpruefung.md
- **Issue:** #51
- **Erstellt:** 2026-12-25

## Was gebaut wird

Ein Befehl auf dem Server prüft alle BuHa-Schritte gegen die Buchungen des Steuerbüros.

## Sichtbare Änderung

- **Heute:** Jeder Schritt wird nur einzeln gemessen.
- **Danach:** Ein Befehl zeigt je Schritt und Sonderfall nur das Urteil, etwa „Zuordnen: erreicht“. Einzelheiten stehen in einem Bericht auf dem Server.
- **Was wegfällt oder schlechter wird:** Nichts.

## Definition of Done

Das Ticket nennt je Schritt das Urteil ohne Zahlen, und jede Fehlerursache hat eine eigene Folgeaufgabe.

## Wie geprüft wird

Tests mit erfundenen Daten prüfen das Messen selbst; wie gut BuHa ist, zeigt erst der Lauf am echten Bestand.

## Kritische Anmerkungen

- Die Hinweistext-Prüfung schließt Selbsttreffer nicht ganz aus: Bei aufgeteilten Rechnungen wirkt sie womöglich zu gut.
- Statt nur ja/nein gibt es auch „nicht belegbar“ oder „erreicht“ nur für einen kleinen Teil.
- Die Zielwerte stammen nicht aus dem Ticket: Zuordnen 98 Prozent richtig, die übrigen Schritte 95.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
