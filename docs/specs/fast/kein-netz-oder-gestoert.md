# Mini-Spec: „Kein Netz“ und „BuHa gestört“ verständlich trennen (#281)

Teil von #234 (PWA-Standard, Kennung PWA-07). Vorbild: `unified-inbox-app:inbox/oberflaeche/app.js` (`netzWeg`, `pruefen`, Start: Nachfrage im Takt, zurück erst nach Antwort des Dienstes, `online` nur Anlass zu fragen).

## Ziel

Scheitert das Laden einer Ansicht (Aufgaben, Belege, Übergabe), sagt die Fehlerzeile, welcher Fall vorliegt: das eigene Netz fehlt oder BuHa selbst ist gestört. In beiden Fällen fragt BuHa nach 30 Sekunden von selbst wieder nach, und die Zeile verschwindet erst, wenn BuHa wirklich geantwortet hat. Das gilt auch beim Start der App.

## Scope

App-Code geschätzt 25 Zeilen in 2 Dateien: `src/belege/web/app.js` (drei Loader, `wiederPlanen`/`wiederLaden`, eine neue kleine Funktion für die Fehlerzeile), `src/belege/texte_de.py` (zwei neue Texte). Tests: `tests/test_oberflaeche.py`, `tests/test_anmeldeseite.py` (Browser, Chromium und WebKit, ein Browser je Art und Lauf).

Nicht dabei: die kurzen Meldungen nach einem Tipp (Archivieren, Weglassen, Zuordnen, Anmelden usw.) behalten „Keine Verbindung.“ (`fehler.verbindung`); die Fehlerseite des Webservers beim allerersten Besuch ohne Helfer (Service Worker) liegt bei nginx (henemm-infra); der Helfer `sw.js` bleibt unverändert (Gerüst und Texte liegen schon im Vorrat).

## Festlegungen

- **Neue Texte** im Katalog `texte_de.py`, Du-Form wie bisher:
  - `fehler.netz`: „Kein Netz. BuHa versucht es von selbst wieder.“
  - `fehler.dienst`: „BuHa ist gerade gestört, an deinem Netz liegt es nicht. BuHa versucht es von selbst wieder.“
- **Eine Funktion für die Fehlerzeile** aller drei Loader (`aufgabenLaden`, `belegeLaden`, `uebergabeLaden`):
  - kein Status (Abbruch, Netzfehler, Zeitgrenze) → `fehler.netz`;
  - Antwort mit bekanntem Fehlerwort aus `FEHLER_503` (`archiv` → `belege.fehler.archiv`, `merkliste` → `aufgaben.fehler.merkliste`) → dessen eigener Satz wie bisher, auf jeder der drei Ansichten;
  - jede andere Antwort außer 401 (5xx des Webservers mit HTML, 503 ohne oder mit anderem Fehlerwort wie `datenbank`) → `fehler.dienst`.
  - 401 führt wie bisher zur Anmeldung.
- **Nachfragen:** `wiederPlanen` plant die Nachfrage nach 30 s bei `fehler.netz` **und** bei `fehler.dienst`; `online` und das Zurückkehren in die App (`visibilitychange`) fragen in beiden Fällen sofort nach, nur bei sichtbarer Seite. Bekannte Fehlerwörter (`archiv`, `merkliste`) werden weiter nicht von selbst wiederholt (Entscheidung aus #240, dort bleibt „Erneut versuchen“).
- **Erst nach echter Antwort weg:** Die drei Loader blenden die Fehlerzeile beim Start des Ladens nicht mehr aus. Sie verschwindet erst, wenn eine Antwort des Dienstes eingeht (`ansicht()` blendet sie dann aus) oder die Anmeldung erscheint. Scheitert auch die neue Nachfrage, bleibt die Zeile stehen und zeigt den Satz für den neuen Fall.
- **Verworfene Alternative:** ein dritter Satz „BuHa antwortet nicht“ für Zeitgrenze bei vorhandenem Netz. Ohne Abfrage fremder Server nicht sicher unterscheidbar (PWA-13); das Vorbild nennt diesen Fall ebenfalls „ohne Netz“. Würde ADR-0033 (auf erprobten PWAs aufbauen) für diesen Punkt aufgegeben, käme sie in Frage.
- Keine echten Belegdaten in Tests und Doku; nur erfundene.

## Acceptance Criteria

- **AC-1:** Given der Helfer hat die App im Vorrat und das Gerät ist ohne Netz / When BuHa gestartet wird / Then zeigt die Fehlerzeile „Kein Netz. BuHa versucht es von selbst wieder.“ samt „Erneut versuchen“, keine leere Seite und nicht die Anmeldeseite.
- **AC-2:** Given das Netz ist da, aber `/api/aufgaben` antwortet 502 mit einer HTML-Seite / When BuHa gestartet wird / Then zeigt die Fehlerzeile „BuHa ist gerade gestört, an deinem Netz liegt es nicht. BuHa versucht es von selbst wieder.“; dasselbe bei 503 ohne Fehlerwort und bei 503 `datenbank` auf den Belegen.
- **AC-3:** Given die Fehlerzeile zeigt den Satz für „BuHa gestört“ und die Seite ist sichtbar / When 30 Sekunden vergehen / Then fragt BuHa `/api/aufgaben` von selbst neu ab; antwortet der Dienst jetzt, erscheint die Liste und die Fehlerzeile ist weg.
- **AC-4:** Given die Fehlerzeile zeigt „Kein Netz …“ / When das Netz zurückkommt (`online`), der Dienst aber noch nicht geantwortet hat / Then bleibt die Fehlerzeile sichtbar, bis die Antwort da ist; erst mit der Antwort erscheint die Liste und die Zeile verschwindet.
- **AC-5:** Given `/api/aufgaben` antwortet 503 `merkliste` bzw. `/api/belege` 503 `archiv` / When die Ansicht geladen wird / Then steht wie bisher deren eigener Satz da und es gibt nach 61 Sekunden keine neue Anfrage (bisheriger Test `test_240_ac4…` bleibt grün); auf der Übergabe zeigt 503 `archiv` ebenfalls „Das Archiv ist gerade nicht erreichbar.“
- **AC-6:** Given ein Fehler beim Archivieren oder einem anderen Tipp ohne Netz / When die kurze Meldung erscheint / Then lautet sie wie bisher „Keine Verbindung.“

## Was darf sich nicht ändern

- 401 führt zur Anmeldung, „Erneut versuchen“ lädt neu, die Nachfrage läuft nur bei sichtbarer Seite (#240), das Archiv und alle Tipp-Meldungen bleiben unberührt.

## Test Plan

Browser-Tests in `tests/test_oberflaeche.py` bzw. `tests/test_anmeldeseite.py` für AC-1 bis AC-6 (Helfer an und `set_offline` für den Start ohne Netz; `route` mit 502-HTML, 503 ohne Wort und 503 `datenbank`; `clock.fast_forward` für die 30 s; aufgehaltene Antwort für AC-4). Bestehende Prüfungen auf „Keine Verbindung.“ in der Ladezeile werden auf die neuen Sätze angepasst (u. a. `test_ac2_401_zeigt_anmeldung_netzfehler_zeigt_keine_verbindung`: „5xx gilt wie ein Netzfehler“ wird „5xx heißt gestört“; `test_ac2_start_ohne_netz_zeigt_keine_verbindung`; #240-Hilfen). Zuerst rot, dann grün; danach Lauf der betroffenen Testdateien in Chromium und WebKit.

## Definition of Done

Alle AC belegt, betroffene Tests grün, beide Fälle im lokal gestarteten Dienst mit erfundenen Daten im Browser durchgespielt (ohne Netz und mit gestörtem Dienst), ausgeliefert und auf dem Server aktiv.

## Klarstellungen

- Belege mit 503 `datenbank` zeigten bisher „Das Archiv ist gerade nicht erreichbar.“, künftig den Satz für „BuHa gestört“ samt Nachfrage nach 30 s; das Archiv selbst ist dabei erreichbar, gestört ist BuHas Datenbank.
- Eine Zeitgrenze (Dienst antwortet 10 s lang nicht) zählt als „Kein Netz“, siehe verworfene Alternative.
- #280 (frische Daten bei Rückkehr) berührt denselben Abschnitt `visibilitychange` in `app.js`; vor der Umsetzung den Hauptstand holen.
