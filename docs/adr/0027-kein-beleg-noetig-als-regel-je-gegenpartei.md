# ADR-0027: „Kein Beleg nötig“ als Regel je Gegenpartei, wirksam beim Lesen

- **Status:** gilt
- **Datum:** 2026-12-26
- **Quelle:** Issue #155 (Epic #152), Spec `docs/specs/fast/belegquelle-je-lieferant.md`; ergänzt ADR-0011
- **Entscheidung von:** Tech Lead (Intake zu #155)

## Kontext

„Kein Beleg nötig“ (#84) gilt je einzelner Zahlung. Bei Gegenparteien, die nie einen Beleg schicken (etwa Bankgebühren),
müsste jede neue Zahlung von Hand erledigt werden.

## Entscheidung

- Beim Setzen von „Kein Beleg nötig“ gibt es die Wahl „immer bei dieser Gegenpartei“. Sie legt eine Regel in der Tabelle
  `ohne_beleg_regel` an (Gegenpartei, Grund, Datum).
- Die Regel wirkt **beim Lesen**: Zahlungen einer Gegenpartei mit Regel erscheinen nicht mehr als offen und zählen in der
  Übergabe als „ohne Beleg“. Es werden keine Einträge je Zahlung kopiert; Aufheben der Regel macht alle Zahlungen wieder offen,
  ohne dass etwas nachgetragen oder gelöscht werden muss.
- Regeln stehen in der Aufgabenliste unter eigener Überschrift, jede mit „Aufheben“; sie sind keine Aufgabe. Einzelentscheidungen
  bleiben unverändert.

## Alternative

Beim Setzen alle bisherigen und künftigen Zahlungen einzeln mit „Kein Beleg nötig“ eintragen: Aufheben müsste jeden Eintrag
wieder entfernen, und neue Zahlungen blieben bis zum nächsten Lauf offen. Die Regel beim Lesen ist einfacher und umkehrbar.
