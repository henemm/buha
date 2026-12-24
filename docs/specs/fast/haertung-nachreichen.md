# Härtungen „Beleg nachreichen“ (#113)

Folgearbeit aus der Gegenprüfung von #85. Baut auf `docs/specs/fast/beleg-nachreichen.md` auf; dort Gesagtes gilt weiter, außer es wird hier geändert. Keine sichtbare Umgestaltung, keine neuen Texte.

## Ziel

Ablegen und Zuordnen eines nachgereichten Belegs gelingen nur gemeinsam; die große Größengrenze gilt nur für das Nachreichen; Dateinamen werden strenger geprüft und in der Leiste genau so gezeigt, wie sie heißen; eine unbekannte Zahlung meldet immer „nicht gefunden“.

## Festlegungen

- **F001 Zuordnen und Archivieren gemeinsam:** `zuordnung.Speicher.nachreichen` bekommt einen optionalen Schritt `ablegen`. Er läuft innerhalb derselben Schreib-Transaktion, nachdem die neue Zeile eingefügt ist und bevor sie festgeschrieben wird. Scheitert er, wird die Transaktion zurückgerollt (keine Zeile) und der Fehler weitergegeben. Kann die Zeile nicht eingefügt werden (Zahlung schon zugeordnet, „Kein Beleg nötig“, Datei vergeben) oder ist die Datenbank belegt, wird nichts archiviert. Der Dienst ruft das Archivieren nur noch über diesen Schritt auf. `quell_info = {"finom_id": …}` bleibt (Herkunft „nachgereicht bei Zahlung X“); weil nur nach gesicherter Zuordnung archiviert wird, stimmen Herkunft und Zuordnung überein. Restfall: Scheitert erst das Festschreiben nach gelungenem Archivieren (z. B. Platte voll), bleibt die Datei ohne Zuordnung im Archiv; erneutes Nachreichen zur selben Zahlung gelingt.
- **F003 Größe je Weg:** die App behält die Vorgabe von aiohttp (1 MB je Anfrage). Nur `POST /api/zahlungen/{finom_id}/beleg` liest bis `NACHREICHEN_MAX` plus 64 KB (`anfrage.clone(client_max_size=…)`). Größer: weiter 413 `gross`.
- **F005 Leiste:** in `app.js` wird `{name}` mit einer Ersetzungsfunktion eingesetzt, damit `$&`, `$1` usw. im Dateinamen bzw. Zahlungsnamen wörtlich erscheinen (beide Leisten-Meldungen).
- **F006 Reihenfolge:** zuerst prüfen, ob die Zahlung offen ist (sonst 404), dann Größe, Name und Art.
- **F007 Dateiname:** `X-Dateiname` wird streng als UTF-8 dekodiert; ungültiges UTF-8 → 400 `format`. Abgewiesen werden auch Steuerzeichen (Unicode-Kategorien `Cc` einschließlich DEL 0x7f und `Cf`, u. a. Bidi-Steuerzeichen U+202A–U+202E, U+2066–U+2069).
- **F004 Klarstellung (kein Code):** Liegt dieselbe Datei schon aus dem Postfach im Archiv, wird nichts neu geschrieben; ihre Herkunft bleibt „Postfach“, die Zuordnung gilt trotzdem. In der Spec von #85 ergänzt.

## Acceptance Criteria

- **AC-1:** Scheitert das Archivieren beim Nachreichen, steht danach keine Zeile in `zuordnung`; die Antwort ist 503 `archiv`.
- **AC-2:** Ist die Datenbank beim Nachreichen belegt (Schreibsperre gehalten), kommt 409 `lauf`, und im Archiv liegt nichts Neues.
- **AC-3:** Ein gewöhnliches Nachreichen legt die Datei weiter unverändert mit `quelle = "nachgereicht"` und der Zahlungskennung ab und ordnet sie zu (alte Tests von #85 bleiben grün).
- **AC-4:** Ein anderer Weg (z. B. `POST /token`) mit einem Körper über 1 MB wird mit 413 abgewiesen; das Nachreichen nimmt weiter Dateien bis 20 MB an.
- **AC-5:** Eine unbekannte Zahlung mit unpassender Datei ergibt 404, nicht 400.
- **AC-6:** Dateinamen mit DEL (0x7f), einem Bidi-Steuerzeichen (U+202E) oder ungültigem UTF-8 (`%FF`) werden mit 400 `format` abgewiesen; nichts geschrieben.
- **AC-7:** Heißt die Datei `Rechnung $& 1.pdf`, zeigt die Leiste nach dem Ablegen wörtlich „Beleg abgelegt: Rechnung $& 1.pdf“.

## Scope

App-Code: `src/belege/zuordnung.py` (`nachreichen` mit Schritt `ablegen`), `src/belege/dienst.py` (Reihenfolge, Größe je Weg, Dateiname, Aufruf), `src/belege/web/app.js` (zwei Ersetzungen). Etwa 40 Zeilen, drei Dateien. Dazu ein Satz in `docs/specs/fast/beleg-nachreichen.md` (F004, F001). Keine neuen Abhängigkeiten, Berechtigungen oder Texte. Nicht dabei: Änderungen an Archiv-Metadaten bestehender Belege.

## Test Plan

Rot zuerst: `tests/test_zuordnung.py` (Rollback bei scheiterndem `ablegen`, kein Aufruf bei abgewiesener Zuordnung), `tests/test_dienst.py` (AC-1, AC-2, AC-4, AC-5, AC-6), `tests/test_oberflaeche.py` (AC-7). Dann umsetzen bis grün, danach die betroffenen Testdateien.

## Definition of Done

Alle AC erfüllt, betroffene Tests grün, auf dem Server ausgeliefert nach `docs/betrieb.md`, Stand im Issue.
