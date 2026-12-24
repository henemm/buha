# ADR-0010: Claude holt weggelassene Anhänge auf Ja zurück

- **Status:** gilt
- **Datum:** 2026-12-23
- **Entscheidung von:** Betreiber. Nur der Betreiber hebt diese ADR auf.

## Kontext

Mit #17 lässt Claude offene Anhänge auf Ja des Betreibers weg. Die Web-App kann einen weggelassenen Anhang nur über „Rückgängig“ direkt nach dem eigenen Klick zurückholen; eine Liste der weggelassenen Anhänge gibt es nicht. Ein von Claude weggelassener Anhang wäre damit praktisch endgültig, der geplante Satz „holt der Betreiber in BuHa zurück“ falsch.

## Entscheidung

Der Konnektor bekommt ein drittes Schreibwerkzeug: Claude nennt die weggelassenen Anhänge und holt einen davon nach ausdrücklichem Ja zurück in die offenen Anhänge (derselbe Weg wie „Rückgängig“ der Web-App). Verworfen: nur ehrlicher Text mit späterer Liste in BuHa; erst eine Ansicht der weggelassenen Anhänge in BuHa bauen.

## Wortlaut des Betreibers

Auswahl „Claude kann zurückholen (Recommended)“ am 23.12.2026.

## Folgen

Anweisungstext und Antworten sagen, dass Claude Weggelassenes zurückholen kann. Löschen bleibt ausgeschlossen.
