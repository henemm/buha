# ADR-0031: Zahlungen an Finanzbehörden automatisch als „Kein Beleg nötig“, wirksam beim Lesen

- **Status:** gilt
- **Datum:** 2026-12-27
- **Quelle:** Issue #203 (Teil von Epic #152), Spec `docs/specs/fast/finanzamt-regel.md`; baut auf [ADR-0027](0027-kein-beleg-noetig-als-regel-je-gegenpartei.md) auf
- **Entscheidung von:** Tech Lead (Intake zu #203)

## Kontext

Steuerzahlungen brauchen keinen Beleg, standen aber unter „Zahlungen ohne Beleg“, solange der Betreiber sie nicht je
Gegenpartei von Hand zur Regel machte (#14: „Alles Eindeutige erledigt das Programm allein“).

## Entscheidung

- Eine feste Regel (Wortliste und Muster, kein Modell) erkennt Zahlungen an und Erstattungen von Finanzbehörden aus
  Gegenpartei und Verwendungszweck. Sie wirkt wie die Regel je Gegenpartei **beim Lesen**: erkannte Zahlungen erscheinen
  nicht mehr als offen und zählen in der Übergabe als „ohne Beleg“ mit Grund; nichts wird je Zahlung kopiert.
- Gespeichert wird nur der Schalter des Betreibers (Tabelle `automatik_aus`, Zeile = ausgeschaltet). Einzeleintrag und
  zugeordneter Beleg gehen der Regel vor.
- In der Web-App steht die Regel als eigene Zeile in der Gruppe der Regeln, mit „Ausschalten“ und „Einschalten“.

## Alternative

Beim täglichen Lauf je erkannter Zahlung einen Eintrag in `ohne_beleg` schreiben: Ausschalten müsste alle Einträge
wieder trennen von denen, die der Betreiber selbst gesetzt hat, und Verbesserungen der Regel wirkten nicht rückwirkend.
Auch ein Schalter je einzelner Zahlung wurde verworfen: mehr Oberfläche für denselben Nutzen.
