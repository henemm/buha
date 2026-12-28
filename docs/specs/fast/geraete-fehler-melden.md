# Mini-Spec: Fehler und Hänger vom Gerät an den eigenen Dienst melden (#286)

Anlass: PWA-Standard, Anforderung PWA-25 (henemm-infra#1027), Teil von #234. Vorbild: Kotoba `client/src/trace.js` (Fahrtenschreiber auf dem Gerät, Wachhund, Senden in Paketen) und `server/src/routes/device-log.js` (Annahme hinter der Anmeldung, Grenzen, einmal je Gerät und Nummer, begrenzte Aufbewahrung). Alle Beispieldaten in Tests sind erfunden.

## Ziel

Bricht die Web-App BuHa auf einem Gerät mit einem Fehler ab oder hängt eine Anfrage, schreibt die App das auf dem Gerät mit und schickt es beim nächsten gelungenen Kontakt an den BuHa-Dienst. Der Dienst bewahrt die Zeilen 60 Tage auf. Die Zeilen tragen nie Belegdaten: keine Suchbegriffe, keine Absender, Beträge, Dateinamen oder Kennungen von Belegen und Zahlungen.

## Scope

- `src/belege/web/spur.js` (neu, Fahrtenschreiber nach Kotoba `trace.js`):
  - Ablage in `localStorage` (Schlüssel `buha.spur`, `buha.spur.gesendet`, `buha.spur.geraet`), nicht IndexedDB; höchstens 3000 Zeilen und 7 Tage, die neuesten bleiben (`gekuerzt(zeilen, jetzt)`). Zeile `{s: Nummer, t: Zeit in ms, k: Art, d: Angaben}`; die Nummer steigt und fällt nie unter die zuletzt gesendete. Geschrieben wird gebündelt nach 1 s, beim Verbergen der Seite sofort.
  - `notieren(art, angaben)` wirft nie und wartet nie; ist `localStorage` gesperrt oder voll, bleiben die Zeilen im Speicher dieses Laufs.
  - Arten: `start` (Fassung der App, online, installiert, Helfer aktiv), `sichtbar`, `verborgen`, `online`, `offline`, `anfrage` (Pfad, Dauer, Ergebnis: Status, `netz` oder `zeitgrenze`), `haengt` (Pfad und Dauer einer Anfrage, die nach 5 s, 30 s und 120 s noch offen ist, je einmal), `stau` (der Wachhund kam bei sichtbarer Seite mehr als 5 s zu spät: die Seite war blockiert), `fehler` (Meldung, Datei:Zeile), `ablehnung` (Meldung eines nicht abgefangenen Promise-Fehlers).
  - `spurPfad(pfad)`: ohne Abfrage (`?…`) und Anker; jedes Pfadstück, das nicht in der festen Wortliste der Routen von BuHa steht (`api`, `aufgaben`, `zahlungen`, `suche`, `datei`, …), wird `{x}`. Damit sind Kennungen, Suchbegriffe und Regel-Schlüssel nie enthalten.
  - `spurText(text)`: Fehlermeldungen auf 200 Zeichen gekürzt; Abfragen (`?…` bis zum Leerzeichen) entfernt, E-Mail-Adressen → `{adresse}`, Hex-Folgen ab 16 Zeichen → `{x}`, Ziffernfolgen ab 4 Ziffern → `{n}`. Bei `fehler` nur der Dateiname der eigenen Datei und die Zeile, kein voller Pfad.
  - `spurSenden(post)`: schickt ungesendete Zeilen in Paketen zu höchstens 500 (höchstens 10 Pakete je Durchgang, immer nur ein Durchgang zugleich). 400 oder 413: das Paket gilt als gesendet (sonst hielte es alle späteren auf); Netzfehler, 401 oder anderer Status: später erneut.
  - `spurStarten({fassung})`: Ereignisse `error`, `unhandledrejection`, `online`, `offline`, `visibilitychange`, `pagehide`; Wachhund im Sekundentakt nur bei sichtbarer Seite.
- `src/belege/web/app.js`: `spurStarten` als Erstes, vor dem Laden der Texte (ein Hänger dort soll mitgeschrieben werden). `anfrage()` meldet Beginn und Ende jeder Anfrage an die Spur (Pfad über `spurPfad`). Nach einem gelungenen Abruf (2xx) und beim Zurückkehren in die App sendet sie, höchstens einmal je Minute, an `POST /api/geraetelog`; die eigene Sendeanfrage wird nicht als `anfrage` mitgeschrieben.
- `src/belege/web/sw.js`: `/app/spur.js` in die Liste der vorgehaltenen Dateien.
- `src/belege/geraetelog.py` (neu): Tabelle `geraetelog(geraet, nr, zeit, art, daten, empfangen, PRIMARY KEY(geraet, nr))` in `anmeldung.sqlite` (wie `oauth.py`). `pruefen(koerper)` mit festen Grenzen: Gerät 8–64 Zeichen aus `[A-Za-z0-9-]`, 1–500 Zeilen, `s` ganze Zahl ≥ 1, `t` ganze Zahl ≥ 0, `k` aus der festen Liste der Arten oben, `d` flaches Objekt mit höchstens 8 Feldern (Name `[a-z]{1,16}`, Wert Text bis 200 Zeichen, ganze Zahl, Wahrheitswert oder null), als JSON höchstens 2000 Zeichen. `speichern(db, geraet, zeilen, jetzt)`: `INSERT OR IGNORE`, danach Zeilen älter als 60 Tage löschen, in einem Zug.
- `src/belege/dienst.py`: `POST /api/geraetelog` hinter Anmeldung und Herkunftsprüfung (kein `@frei`). Antwort 200 `{"ok": true}`; Körper unlesbar oder außerhalb der Grenzen: 400 `{"fehler": "geraetelog"}`, nichts gespeichert; ohne Sitzung 401, fremde Herkunft 403 (wie jede Route).
- Nicht dabei: Anzeige der Zeilen in der App (Kotoba „Diagnose“), Alarme, ein eigener Befehl zum Nachlesen (Nachlesen auf dem Server direkt aus `anmeldung.sqlite`), Meldungen aus dem Helfer (`sw.js`) selbst.
- Verworfen: Wachhund über Ladetexte im Bildschirm (Kotoba `waitingOn`), weil BuHa keinen einheitlichen Platzhalter „…“ hat; die offene Anfrage ist hier das verlässliche Zeichen eines Hängers. Senden per `sendBeacon`, weil dabei der Herkunfts-Kopf nicht in jedem Browser sicher mitkommt und die Herkunftsprüfung dann ablehnt.

## Acceptance Criteria

- **AC-1:** Given ein angemeldeter Browser (Chromium und WebKit) / When in der App ein nicht abgefangener Fehler und ein nicht abgefangener Promise-Fehler auftreten und danach eine Liste erfolgreich lädt / Then liegen beim Dienst je eine Zeile `fehler` (mit `app.js:<Zeile>` oder `spur.js:<Zeile>`, ohne vollen Pfad) und `ablehnung` mit der gekürzten Meldung, dazu eine Zeile `start`.
- **AC-2:** Given eine Anfrage an `/api/aufgaben`, deren Antwort der Test 6 s zurückhält / When die Seite dabei sichtbar ist / Then liegt beim Dienst nach dem nächsten Senden eine Zeile `haengt` mit Pfad `/api/aufgaben` und Dauer ≥ 5000 ms; eine Anfrage, die an der Zeitgrenze abbricht, steht als `anfrage` mit Ergebnis `zeitgrenze`.
- **AC-3:** Given eine Suche mit einem erfundenen Suchbegriff und Abrufe von Pfaden mit Beleg- und Zahlungskennungen / When die Zeilen beim Dienst ankommen / Then enthält keine gespeicherte Zeile den Suchbegriff, eine Kennung, eine Abfrage (`?`) oder eine E-Mail-Adresse; die Pfade stehen als `/api/zahlungen/{x}/suche` bzw. `/api/aufgaben/{x}/datei`. `spurPfad` und `spurText` erfüllen das auch für jede Route aus `dienst.app_bauen` (Test über die Routenliste).
- **AC-4:** Given der Dienst / When `POST /api/geraetelog` ohne Sitzung, mit fremder Herkunft oder mit einem Körper außerhalb der Grenzen (unbekannte Art, verschachtelte Angaben, zu langer Text, mehr als 500 Zeilen, falsches Gerät) kommt / Then antwortet er 401, 403 bzw. 400 und speichert nichts; mit Sitzung und gültigem Körper 200, dieselbe Zeile zweimal gesendet steht einmal da, und Zeilen älter als 60 Tage sind nach dem nächsten Speichern weg.
- **AC-5:** Given ein Browser, in dem `localStorage` jeden Zugriff verweigert, oder ein Dienst, der `/api/geraetelog` mit 500 beantwortet / When die App startet und Listen lädt / Then zeigt sie die Aufgaben wie sonst, ohne Fehlermeldung; Zeilen, deren Senden scheiterte (Netz, 401, 500), gehen beim nächsten gelungenen Senden mit hinauf, ein mit 400 abgewiesenes Paket hält spätere nicht auf.
- **AC-6:** Given mehr als 3000 Zeilen oder Zeilen älter als 7 Tage im Gerätespeicher / When die Spur geladen oder fortgeschrieben wird / Then bleiben nur die neuesten 3000 Zeilen der letzten 7 Tage, und die Nummer neuer Zeilen liegt über der zuletzt gesendeten.

## Was darf sich nicht ändern

- Sichtbares Verhalten der App: keine neue Anzeige, kein neuer Text, keine zusätzliche Wartezeit beim Start (die Spur wartet nie).
- Alle übrigen Routen, die Anmeldung und die Herkunftsprüfung; `@frei` bleibt auf denselben Handlern.
- Ausnahme PWA-11 (keine Belegdaten auf dem Gerät) bleibt wahr: die Spur enthält keine.

## Test Plan

- `tests/test_geraetelog.py` (neu, ohne Browser): AC-4 über den aiohttp-Testclient; `pruefen` mit Grenzfällen.
- `tests/test_spur.py` (neu, Browser über die gemeinsame Fixture `browser`, Chromium und WebKit): AC-1, AC-2, AC-3 (Inhalt von `anmeldung.sqlite` nach dem Lauf gegen Suchbegriff, Kennungen, `?`, `@` geprüft), AC-5, AC-6 (reine Funktionen per `import('/app/spur.js')`).
- Zuerst rot, dann grün; danach die betroffenen Tests (`test_dienst.py`, `test_oberflaeche.py`, `test_auslieferung.py`) und der Durchlauf als Nutzer im lokalen Dienst mit Blick in die Datenbank.

## Definition of Done

- Alle AC belegt, CI grün, im Hauptstand und auf dem Server ausgeliefert; Nachweis auf dem Server: nach einem Aufruf der App stehen Zeilen `start` und `anfrage` in `anmeldung.sqlite` (Auszählung bleibt auf dem Server). `docs/pwa-standard.json` braucht keine Ausnahme mehr für PWA-25.

## Klarstellungen

Tech Lead, 27.12.2026, nach der ersten Gegenprüfung:

- **Grenze für `s` und `t`:** `pruefen` nimmt nur ganze Zahlen bis 2^63−1 an (größte Zahl, die SQLite speichert). Größere Werte sind „außerhalb der Grenzen“: 400 `{"fehler": "geraetelog"}`, nichts gespeichert; nie 500, sonst hielte das Paket auf dem Gerät alle späteren auf. Dasselbe gilt für ganze Zahlen in `d`.
- **Dateinamen in Meldungen:** `spurText` ersetzt jedes Wort mit Dateiendung (Buchstaben, Ziffern, `_`, `-`, `.` vor einer Endung aus 2–4 Buchstaben oder Ziffern, etwa `.pdf`, `.xml`, `.jpg`, `.zip`), samt eines davorstehenden Pfads, durch `{datei}`. Ausgenommen sind nur die eigenen Dateien der App (`app.js`, `spur.js`, `sw.js`, `viewport.js`), damit `fehler` weiter `app.js:<Zeile>` trägt. Das Entfernen einer Abfrage bleibt „bis zum Leerzeichen“.

Tech Lead, 27.12.2026, nach der zweiten Gegenprüfung:

- **Nie 500 auf einen Körper:** `pruefen` weist jeden Körper ab, den `speichern` nicht ablegen kann: `k` muss Text sein, Texte müssen sich als UTF-8 schreiben lassen (kein allein stehendes Surrogat). Die App schreibt solche Texte nicht: `spurText` kürzt nie mitten durch ein Zeichenpaar (Emoji) und entfernt allein stehende Surrogate.
- **Dateinamen:** „Buchstaben“ heißt alle Buchstaben und Ziffern (Unicode, also auch Umlaute), dazu `_`, `-`, `.`, `(`, `)`. Ein Satzzeichen direkt nach der Endung („…pdf.“, „…pdf,“) hindert das Ersetzen nicht. Dateinamen mit Leerzeichen werden nur ab dem letzten Wort ersetzt; das genügt, weil Ziffernfolgen ab 4 Ziffern ohnehin `{n}` werden und app.js Pfade URL-kodiert. Dass auch „v1.23“, „12.50“ oder Teile von Adressen zu `{datei}` werden, ist gewollt (lieber zu viel als zu wenig entfernt).

Tech Lead, 27.12.2026, nach der dritten Gegenprüfung (Entscheidung: weiter, Regel robuster statt weiterer Zeichenlisten):

- **Dateinamen, endgültig:** `spurText` formt den Text zuerst nach NFC um. Ein Dateiname ist jede Folge von Zeichen ohne Leerraum und ohne die Trenner `/ \ : ; , " ' < > | ? #` vor einer Endung aus 2–4 Buchstaben oder Ziffern; er wird samt davorstehendem Pfad `{datei}`. Damit sind zerlegte Umlaute, Emoji und jedes andere Schriftzeichen im Namen erfasst. Die vier eigenen Dateien und `app.js:<Zeile>` bleiben wie im Block davor.
- **Eigene Dateien:** Ausgenommen sind alle Skripte der App unter `src/belege/web/` (Stand jetzt `app.js`, `spur.js`, `sw.js`, `viewport.js`, `tastatur.js`); ein Test hält die Liste mit den vorhandenen Dateien gleich.

Tech Lead, 28.12.2026, nach dem Qualitätstor:

- **Änderungsnotiz (Regel aus #238 geht vor „kein neuer Text“):** Jede Änderung an `web/` braucht eine neue Notiz in „Was ist neu“. Die Spur bekommt deshalb `notiz.6` mit genau diesem Wortlaut, sonst kein neuer Text:
  - `notiz.6.satz`: „BuHa merkt sich jetzt Fehler und Hänger auf deinem Gerät und meldet sie, damit sie behoben werden können.“
  - `notiz.6.punkt.1`: „Dabei gehen keine Belegdaten mit: keine Absender, Beträge, Dateinamen oder Suchbegriffe.“
  - `tests/notizen_stand.json` endet mit dem neuen Stand der App und der Nummer 6.

Tech Lead, 28.12.2026, nach dem Neuaufsetzen auf den Hauptstand:

- **Nummer der Notiz:** Der Hauptstand hat inzwischen die Notizen 6 und 7 (#254, #318). Die Spur-Notiz steht deshalb als `notiz.8` (`notiz.8.satz`, `notiz.8.punkt.1`) mit unverändertem Wortlaut wie oben; `tests/notizen_stand.json` endet mit dem Stand der App und der Nummer 8. Kommt vor der Auslieferung eine weitere Notiz in den Hauptstand, zählt die Nummer weiter, der Wortlaut bleibt.
- **Nachtrag, gleicher Tag:** Mit #316 kam Notiz 8 in den Hauptstand; die Spur-Notiz ist jetzt `notiz.9` (`notiz.9.satz`, `notiz.9.punkt.1`), Wortlaut unverändert, `tests/notizen_stand.json` endet mit dem Stand der App und der Nummer 9.
- **Zweiter Nachtrag, gleicher Tag:** Mit #326 kam Notiz 9 in den Hauptstand; die Spur-Notiz ist jetzt `notiz.10` (`notiz.10.satz`, `notiz.10.punkt.1`), Wortlaut unverändert, `tests/notizen_stand.json` endet mit dem Stand der App und der Nummer 10.
- **Dritter Nachtrag, gleicher Tag:** Mit #317 kam Notiz 10 in den Hauptstand; die Spur-Notiz ist jetzt `notiz.11` (`notiz.11.satz`, `notiz.11.punkt.1`), Wortlaut unverändert, `tests/notizen_stand.json` endet mit dem Stand der App und der Nummer 11.
