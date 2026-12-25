---
spec_file: docs/specs/datev/gesamtpruefung.md
spec_sha256: 690e5d187fc8cdd0226b8470ede002647039f35bfea0b1cadb3e4648d263a697
spec_frozen_sha256: 9e134e1dfc7b224626891bdc25579d31d844d815f91f2a1e3d2cb3502a957ea9
---

# PO-Briefing: gesamtpruefung-datev

- **Spec:** docs/specs/datev/gesamtpruefung.md
- **Issue:** #51
- **Erstellt:** 2026-12-25

## Was gebaut wird

Ein Aufruf auf dem Server prüft alle BuHa-Schritte gegen die Buchungen des Steuerbüros.

## Sichtbare Änderung

- **Heute:** Jeder Schritt wird einzeln gemessen; einen gemeinsamen Durchlauf gibt es nicht.
- **Danach:** Ein Befehl zeigt je Schritt nur das Urteil, etwa „Zuordnen: erreicht“. Einzelheiten stehen in einem Bericht auf dem Server.
- **Was wegfällt oder schlechter wird:** Nichts.

## Definition of Done

Das Ticket nennt je Schritt das Urteil ohne Zahlen, und jede Fehlerursache hat eine eigene Folgeaufgabe.

## Wie geprüft wird

Tests mit erfundenen Daten prüfen das Messen selbst; wie gut BuHa ist, zeigt erst der Lauf am echten Bestand.

## Kritische Anmerkungen

- Statt Ja/Nein kann auch „nicht belegbar“ oder „nur für kleinen Teil der Belege erreicht“ herauskommen.
- Nicht alle Barbelege werden verglichen; privat Bezahltes erscheint nur gesondert, wenn BuHa es selbst erkennt.
- Die Zielwerte stammen nicht aus dem Ticket: Zuordnen 98 Prozent, die übrigen Schritte 95 Prozent richtig.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
