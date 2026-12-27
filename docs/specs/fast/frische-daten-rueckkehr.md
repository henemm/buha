# Mini-Spec: Frische Daten bei Rückkehr in die App (PWA-05)

Issue: #280 (Teil von #234, Herkunft henemm-infra#1027). Workflow: `frische-daten-rueckkehr`, Fast Track.

## Problem und Ziel

Wer BuHa im Hintergrund offen lässt und später zurückkehrt, sieht den alten Stand: Was der tägliche Lauf oder der
Konnektor inzwischen geändert hat, erscheint erst nach Neuladen. #240 lädt bei Rückkehr nur nach einem Netzfehler neu.

Danach: Bei Rückkehr in die App (`visibilitychange` sichtbar, `focus`, `online`) fragt die Seite still beim Dienst
nach, ob sich die gezeigte Ansicht geändert hat. Nur dann zeichnet sie neu; Auswahl, offene Detailansicht, gewähltes
Quartal und Suchtext bleiben. Während gearbeitet wird, fragt sie nicht.

## Grundlage

PWA-Standard `PWA-05`, Vorbild `event-planer:paula/web/app.js#frisch`, `#mindestStand`, `event-planer:paula/dienst.py#stand`
(`?seit=<stand>` → 304). BuHa hat keine Standnummer; der Stand ist ein Prüfwert über den Inhalt der Antwort. Statt
`mindestStand` verwirft der vorhandene Zähler `ladung` jede Antwort, nach der schon neu geladen wurde.

Verworfen: Vergleich nur im Browser (immer volle Antwort, kein 304) — kostet bei jeder Rückkehr die ganze Liste;
HTTP-`ETag` — der Browser verbirgt 304 vor `fetch`, die Seite erführe nicht, ob sich etwas geändert hat.

## Scope

| Datei | Änderung |
|---|---|
| `src/belege/dienst.py` | `/api/aufgaben`, `/api/belege`, `/api/uebergabe` geben ein Feld `stand` mit (erste 16 Hex-Zeichen von SHA-256 über das sortierte JSON ohne `stand`); `?seit=<stand>` mit gleichem Stand → 304 ohne Inhalt, mit `Cache-Control: no-store` |
| `src/belege/web/app.js` | `frisch()` bei Rückkehr; `holen` kennt 304; stilles Neuzeichnen der drei Ansichten ohne `ansicht()`-Rücksetzung von Auswahl und Detail |

Rund 70 Zeilen App-Code. Konnektor und alle schreibenden Wege bleiben unverändert. Nicht dabei: Abfrage im Takt
(nur bei Rückkehr, wie PWA-05 verlangt); Anzeige „neu geladen“.

## Regeln für „nicht stören“

Die Seite fragt bei Rückkehr nicht nach, wenn eines davon gilt (sie fragt dann bei der nächsten Rückkehr):

- die Anmeldung ist zu sehen, oder die Fehlerzeile steht (das übernimmt #240);
- ein Eingabefeld, Auswahlfeld oder Textfeld hat den Fokus (auch die Suche);
- eine Anfrage läuft (Entscheiden, Kein-Beleg, Archivieren/Weglassen, Zuordnen, Hinweis, Nachreichen, Prüfen, Laden);
- im Detail steht Ungesendetes: Text im Hinweisfeld, Grund oder Text bei „Kein Beleg nötig“, eine gewählte Datei zum Nachreichen;
- die Prüfansicht der Buchungen ist offen.

## Acceptance Criteria

- **AC-1:** Hat sich der Inhalt von `/api/aufgaben` seit dem Laden geändert (erfundener neuer Anhang), zeigt die Aufgabenliste ihn nach `visibilitychange` (sichtbar), `focus` oder `online` ohne Neuladen der Seite; die Zahl in der Navigation stimmt.
- **AC-2:** Ebenso zeigen die Belegliste einen neuen erfundenen Beleg und die Übergabe den geänderten Stand nach Rückkehr; das gewählte Quartal der Übergabe bleibt gewählt.
- **AC-3:** Hat sich nichts geändert, antwortet der Dienst auf `?seit=<stand>` mit 304 ohne Inhalt; die Seite zeichnet nichts neu (die DOM-Knoten der Liste bleiben dieselben). Ohne `seit` oder mit anderem Stand kommt wie bisher 200 mit allen Feldern und zusätzlich `stand`.
- **AC-4:** Ist eine Aufgabe, Zahlung oder ein Beleg gewählt und noch vorhanden, bleibt er nach dem Auffrischen gewählt, die Detailansicht bleibt offen (auch in Handygröße) und der Suchtext bleibt stehen. Ist er nicht mehr vorhanden, schließt das Detail und die Liste steht ohne Fehlermeldung.
- **AC-5:** Gilt eine der Regeln für „nicht stören“ (Fokus im Hinweisfeld oder in der Suche, Text im Hinweisfeld ohne Fokus, eine laufende Anfrage, offene Prüfansicht), fragt die Seite bei Rückkehr nicht beim Dienst nach und das Bild bleibt unverändert; bei der nächsten Rückkehr ohne diese Lage kommt der neue Stand.
- **AC-6:** Kommt die Antwort des stillen Nachfragens erst, nachdem die Ansicht gewechselt oder neu geladen wurde, wird sie verworfen (Zähler `ladung`); ein Netzfehler beim stillen Nachfragen zeigt keine Fehlerzeile und ändert das Bild nicht.
- **AC-7:** Im Hintergrund (Seite nicht sichtbar) fragt die Seite nicht nach.

## Test Plan

- `tests/test_dienst.py`: `stand` vorhanden, stabil bei gleichem Inhalt, anders bei geändertem; `?seit=` gleich → 304 leer mit `no-store`, ungleich → 200 (AC-3). Nur erfundene Belege.
- `tests/test_oberflaeche.py` (Playwright, Chromium und WebKit, Handy- und Desktopgröße wo AC-4 es verlangt): Dienst-Antwort per Route geändert, dann `visibilitychange`/`focus`/`online` → neuer Eintrag sichtbar (AC-1, AC-2); unverändert → 304 und dieselben Knoten (AC-3); Auswahl, Detail, Quartal, Suchtext bleiben bzw. Detail schließt bei verschwundenem Eintrag (AC-4); je eine Lage aus „nicht stören“ → keine Anfrage an den Endpunkt, danach ohne sie → Anfrage und neues Bild (AC-5); verzögerte Antwort nach Ansichtswechsel und Netzfehler beim Nachfragen (AC-6); `visibilityState` hidden → keine Anfrage (AC-7).
- Zuerst rot, dann grün; danach die betroffenen Testdateien vollständig, einschließlich der #240-Tests.

## Definition of Done

- Alle AC durch Tests belegt, betroffene Testdateien grün.
- Ablauf in BuHa im Browser selbst durchgespielt (ADR-0005): Seite offen lassen, Daten im lokalen Dienst ändern, Rückkehr auslösen; nur erfundene Daten.
- Zusammengeführt und auf dem Server ausgeliefert (docs/betrieb.md), Dienst antwortet.
