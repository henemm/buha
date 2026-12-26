# ADR-0028: Belegquelle je Gegenpartei: gelernt beim Lesen, gespeichert nur Änderungen des Betreibers

- **Status:** gilt
- **Datum:** 2026-12-26
- **Quelle:** Issue #158 (Epic #152), Spec `docs/specs/fast/belegquelle-je-gegenpartei.md`; ergänzt ADR-0026
- **Entscheidung von:** Tech Lead

## Kontext

Seit ADR-0026 leitet die Nachsuche die Absenderadressen je Gegenpartei bei jedem Lauf aus den gespeicherten Paaren ab.
Der Betreiber soll diese Quelle in der Web-App sehen, ergänzen und falsche Adressen ausschließen können.

## Entscheidung

- Die gelernte Quelle bleibt eine Ableitung beim Lesen (ADR-0026) und wird nicht kopiert. Gespeichert werden nur
  Änderungen des Betreibers in der Tabelle `belegquelle` (`bewegungen.sqlite`): Adresse hinzu oder aus, je
  normierter Gegenpartei, mit Zeitpunkt.
- Wirksam ist: abgeleitet ∪ hinzu − aus. Die Nachsuche und die Web-App verwenden dieselbe wirksame Quelle.
- Geändert wird im Zahlungskasten der Web-App (Kasten „Woher kommt der Beleg?“), nur ganze, streng geprüfte Adressen.

## Alternative

Die gelernte Quelle beim Lauf in eine Tabelle kopieren und nur noch dort pflegen: Dann müsste jede neue Bestätigung die
Tabelle nachziehen, und eine vom Betreiber entfernte Adresse käme beim nächsten Lauf zurück, wenn kein Merker dagegen
steht. Kippt, wenn die Ableitung zu langsam wird oder die Quelle außerhalb der Paare gepflegt werden muss (etwa
Portale statt Absender).

## Folgen

Neue Paare wirken sofort ohne Kopierschritt; die Eingaben des Betreibers überstehen jede Neuberechnung. Die Regel
„Adresse bei mehr als einer Gegenpartei zählt nicht“ gilt nur für die Ableitung.
