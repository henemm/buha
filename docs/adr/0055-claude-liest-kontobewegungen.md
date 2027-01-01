# ADR-0055: Claude liest Kontobewegungen, ändert daran aber nichts

- **Status:** gilt
- **Datum:** 2027-01-01
- **Quelle:** Issue #511
- **Entscheidung von:** Betreiber (Umfang: nur suchen und ansehen); Tech Lead (Umsetzung). Den Umfang erweitert nur der Betreiber.

## Kontext

Die Claude-Anbindung kannte Belege, Anhänge und Buchungen, aber keine Zahlungen. Die Frage „Gibt es zu dieser Zahlung einen
Beleg?“ ließ sich im Gespräch nicht beantworten. Kontobewegungen sind vertraulicher als Belegtitel, und Name und
Verwendungszweck schreibt, wer überweist.

## Entscheidung

- **Ein Werkzeug, nur lesend:** `kontobewegungen_suchen` nach Zeitraum, Name oder Verwendungszweck, Betrag und „nur offene“.
  Nicht enthalten: Zuordnen und Lösen, Kontostand, Summen, Überweisungen.
- **So wenig Daten wie nötig:** je Zahlung Datum, Name, Betrag, Zweck, Stand und Beleg; keine eigene Angabe der IBAN (im Zweck kann eine stehen), höchstens 50
  je Antwort, und die Antwort sagt, wenn es mehr sind.
- **Ein Stand, eine Quelle:** `zahlungsstand.py` führt die Leser der Web-App zusammen (geltende Zuordnungen nach
  [ADR-0041](0041-stimmt-nicht-nur-ergaenzend.md), DATEV-Deckung, „Kein Beleg nötig“, Beleg ohne Buchung nach
  [ADR-0051](0051-ersetzen-zuruecknehmen-und-ohne-buchung-offen.md)) und leitet nichts neu ab. Lässt sich eine Zahlung wegen
  eines gleichzeitigen Schreibens nicht einordnen, sagt die Antwort das, statt zu raten.
- **Fremder Text ist kein Auftrag:** Name, Zweck und Dateiname stehen ohne Umbrüche, Steuerzeichen und Listentrenner da, und die Beschreibung des Werkzeugs
  nennt sie Daten.
- **Die Zustimmungsseite und das Fenster „Claude“ nennen Kontobewegungen.** Bestehende Verbindungen gelten weiter: Der
  Betreiber hat dem Umfang zugestimmt.

## Verworfen

- **Zuordnen im Gespräch:** vom Betreiber nicht gewünscht; in der Web-App stehen Beleg und Zahlung nebeneinander ([ADR-0052](0052-abweichung-beim-zuordnen-bestaetigen.md)).
- **Zwei Werkzeuge (Suche und offene Zahlungen):** dieselbe Liste mit einem Schalter genügt, jedes Werkzeug mehr macht die Auswahl
  für Claude unsicherer.
- **Eigene Abfrage für den Stand:** würde sich von der Web-App entfernen, sobald dort eine Regel dazukommt.
