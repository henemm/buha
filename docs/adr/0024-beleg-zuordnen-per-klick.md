# ADR-0024: Beleg per Klick einer Zahlung zuordnen, Vorschläge nach festen Regeln

- **Status:** gilt
- **Datum:** 2026-12-26
- **Quelle:** Issue #167 (Schritt 1 von 3, Epic #152), Spec `docs/specs/fast/beleg-zuordnen.md`; ergänzt #85 (Beleg nachreichen) und ADR-0022
- **Entscheidung von:** Betreiber (Gestaltung Entwurf A, 26.12.2026), Umsetzung Tech Lead

## Kontext

Eine Zahlung ohne Beleg ließ sich bisher nur durch Hochladen einer Datei („Beleg nachreichen“) oder „Kein Beleg nötig“ erledigen. Oft liegt der passende Beleg aber schon im System: als offener Anhang, als Mail ohne Anhang oder als archivierter Beleg, den die automatische Zuordnung nicht erkannt hat. Ihn herunterzuladen und wieder hochzuladen ist umständlich und erzeugt im Archiv nichts Neues.

## Entscheidung

- **Vorschläge nach Regeln, kein Modell:** Merkmale Betrag (exakt gleich, EUR), Rechnungsnummer im Verwendungszweck, Aussteller oder Absender in Gegenpartei oder Zweck (auch gelernt nach #72) mit Zeitfenster. Punkte Nummer 4, Betrag 2, Name 1; dann Abstand in Tagen, dann Prüfsumme. Höchstens drei. Betrag, Nummer und Name sind deterministisch prüfbar, ein Modell bringt hier nichts, was die Regeln nicht schon leisten.
- **Kandidaten:** offene Anhänge, offene Mails ohne Anhang und archivierte Belege, die weder einer Zahlung zugeordnet noch durch DATEV gedeckt sind. Weggelassene nie.
- **Angaben offener Anhänge:** Der tägliche Lauf liest beim Merken und Wiederfinden Betrag, Datum, Aussteller und Nummer aus (wie beim Archivieren) und legt sie im Merklisten-Eintrag ab; Fehler beim Auslesen brechen den Lauf nicht ab.
- **Zuordnen:** neuer Weg `POST /api/zahlungen/{id}/zuordnen`. Ein offener Anhang oder eine Mail kommt dabei unverändert aus dem Postfach ins Archiv; ein archivierter Beleg bekommt nur eine neue Zeile in `zuordnung`. Archiv und bestehende Zeilen werden nie geändert (GoBD).
- **Regel `manuell`:** Die neue Zeile trägt die Regel `manuell`. `bestaetigte()` zählt sie mit, damit #72 daraus Namen lernt und #158 die Belegquelle je Lieferant auswerten kann.

## Alternative

Nur „Beleg nachreichen“ (Nulllinie): funktioniert, kostet aber Herunter- und Hochladen und legt bei offenen Anhängen eine zweite Kopie neben dem Postfach an. Vorschläge durch ein Modell: kippt erst, wenn die Regeln nachweislich zu viele passende Belege übersehen; dann würde ADR-0023 als Vorbild für einen `claude -p`-Aufruf dienen.

## Folgen

Zahlungen ohne Beleg lassen sich mit einem Klick erledigen, wenn der Beleg schon im System liegt. Merklisten-Einträge tragen künftig Angaben. Suche über alle Belege (#170) und das Zuordnen vom offenen Anhang aus (#171) folgen als eigene Schritte; das Lösen einer Zuordnung ist nicht vorgesehen.
