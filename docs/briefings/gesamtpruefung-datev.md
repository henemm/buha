# PO-Briefing: gesamtpruefung-datev

- **Spec:** docs/specs/datev/gesamtpruefung.md
- **Issue:** #51
- **Erstellt:** 2026-12-25

## Was gebaut wird

Ein Befehl prüft, wie gut BuHa schon gebuchte Belege im Vergleich zum Steuerbüro verarbeitet.

## Definition of Done

Der Durchlauf ist gemacht, das Ticket nennt je Schritt das Urteil, und jede Abweichungsursache hat ein Folge-Ticket.

## Wie geprüft wird

Tests mit erfundenen Daten prüfen das Messwerkzeug; wie gut BuHa wirklich ist, zeigt erst der Durchlauf am echten Bestand.

## Kritische Anmerkungen

- Sonderfall „Privat“ fehlt trotz Ticket; ob BuHa private Fälle richtig bucht, wird nicht gesondert sichtbar.
- „Erreicht“ ist auch bei sehr wenigen Vorschlägen möglich: Wie viele Belege abgedeckt sind, hat kein Ziel.
- Sonderfälle bekommen kein eigenes Urteil; Barbeleg, Fremdwährung und Auslandsleistungen mit Steuerumkehr haben keinen eigenen Test.

## Freigabe-Frage

Darf die Gesamtprüfung ohne den im Ticket verlangten Sonderfall „Privat“ gebaut werden?

## Ampel

Ampel: rot
