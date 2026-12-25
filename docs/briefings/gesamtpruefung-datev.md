---
spec_file: docs/specs/datev/gesamtpruefung.md
spec_sha256: 2d27c678ed21fd04ed8616522bfe2972240f8e7ce2bb57d310fbbd2649564842
spec_frozen_sha256: 73cdb828fafbcff869a006f09369aa9ec032e373e085ce8caabe872df60f29de
---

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
