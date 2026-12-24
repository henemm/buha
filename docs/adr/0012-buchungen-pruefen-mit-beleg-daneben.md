# ADR-0012: Buchungen in einer eigenen Prüfansicht mit dem Beleg daneben prüfen

- **Status:** gilt
- **Datum:** 2026-12-23
- **Entscheidung von:** Betreiber. Nur der Betreiber hebt diese ADR auf.

## Kontext

Für #22 lagen zuerst zwei Entwürfe ohne Beleg vor (Auswahllisten oder Wahlkarten). Der Betreiber verwarf beide, weil ein Buchungsvorschlag ohne Blick auf den Beleg nicht zu beurteilen ist. Danach gab es zwei Fassungen mit Belegvorschau.

## Entscheidung

Unsichere Buchungen prüft der Betreiber in einer eigenen Prüfansicht: links der Beleg groß und voll lesbar, ohne Extra-Klick; rechts Grund der Unsicherheit, Lieferant, Konto, Steuer und „Stimmt so“. Danach erscheint sofort die nächste Buchung („1 von 3“), zurück geht es mit „‹ Aufgaben“. Verworfen: Beleg verkleinert über dem Vorschlag in der Aufgabenliste (kleine Schrift schwer lesbar, lange Belege müssen geblättert werden). Belege mit mehreren Steuersätzen sind immer unsicher und zeigen das; das Aufteilen gehört zu #98.

## Wortlaut des Betreibers

„Ohne den Beleg zu sehen, ergibt keine der beiden Alternativen Sinn!“ (Rückmeldung zu den ersten Entwürfen); Wahl der Prüfansicht mit Beleg links am 23.12.2026. Entwürfe im Issue #22.

## Folgen

Jede Prüfung eines Belegs in BuHa zeigt den Beleg selbst, nicht nur seine Angaben. Die Belegdatei darf dafür in BuHa selbst eingebettet werden (nur in der eigenen Seite).

## Ergänzung 23.12.2026: Sicherheitsanzeige und Zoom

Jede Buchung zeigt, wie sicher der Vorschlag ist, als Stufe in Worten mit drei Punkten (Sicher ●●●, Wahrscheinlich ●●○, Unsicher ●○○) und kurzem Grund. Die Stufe folgt festen Regeln (Regel je Lieferant, Lieferant bekannt und immer gleich gebucht, neu oder widersprüchlich oder mehrere Steuersätze), nie einer geschätzten Zahl. Verworfen: Ampel mit farbigem Punkt (sagt die Stufe nur über die Farbe). Der Beleg in der Prüfansicht ist zoombar (vergrößern und verkleinern, ohne die Ansicht zu verlassen, auch bei mehrseitigen PDFs und Bildbelegen).

Wortlaut des Betreibers: „Ich hätte gerne auch einen Indikator, der mir bei jeder Buchung anzeigt, wie sicher du dir bist.“ Wahl der Variante und Zoom-Wunsch am 23.12.2026. Entwürfe im Issue #22.
