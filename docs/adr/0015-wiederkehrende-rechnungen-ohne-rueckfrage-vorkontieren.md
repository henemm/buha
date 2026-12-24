# ADR-0015: Wiederkehrende Rechnungen ohne Rückfrage vorkontieren

- **Status:** gilt
- **Datum:** 2026-12-24
- **Quelle:** Issue #17
- **Entscheidung von:** Betreiber. Nur der Betreiber hebt diese ADR auf.

## Kontext

Rechnungen eines Ausstellers, der in der Buchungshistorie oft gleich gebucht wurde, erscheinen als „Unsicher“ (Beispiel, erfunden: das Steuerbüro „Muster & Partner“, Kurzname „MuP“, viele Male gleich gebucht). Ursachen laut Befund in #2: Der Kurzname zählt nicht, die eigene Anschrift (Ort) zählt als Lieferanten-Hinweis, „Stimmt so“ wirkt nicht beim nächsten Beleg.

## Entscheidung

Ein Aussteller, der in der Historie wiederholt gleich gebucht wurde, wird ohne Rückfrage und ohne erneute Eingabe richtig vorkontiert. Eine Bestätigung oder ein Hinweis gilt für alle weiteren Belege desselben Ausstellers. Abnahme: Kriterien in #2.

## Wortlaut des Betreibers

„[Kurzname des Steuerbüros] taucht ja ständig auf, da sollte die Buchung zu 100 % klar sein“; „Diese Rechnung wurde schon [oft] gebucht. Ich will es dann nicht noch einmal eingeben müssen.“

## Folgen

Die eigene Anschrift wird wie eigene Namen ausgeschlossen, Kurznamen und Aussteller-Aliasse werden gelernt. Der Weg läuft nach Regel (DATEV-Historie, gelernte Zuordnungen), ein Sprachmodell ist nicht nötig.
