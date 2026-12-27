# Adversary Dialog — kein-netz-oder-gestoert
Spec: docs/specs/fast/kein-netz-oder-gestoert.md
Datum: 2026-12-27 21:44

## Checkliste
- [x] **AC-1:** Given der Helfer hat die App im Vorrat und das Gerät ist ohne Netz / When BuHa gestartet wird / Then zeigt die Fehlerzeile „Kein Netz. BuHa versucht es von selbst wieder.“ samt „Erneut versuchen“, keine leere Seite und nicht die Anmeldeseite. — Beleg: AC-1
- [x] **AC-2:** Given das Netz ist da, aber `/api/aufgaben` antwortet 502 mit einer HTML-Seite / When BuHa gestartet wird / Then zeigt die Fehlerzeile „BuHa ist gerade gestört, an deinem Netz liegt es nicht. BuHa versucht es von selbst wieder.“; dasselbe bei 503 ohne Fehlerwort und bei 503 `datenbank` auf den Belegen. — Beleg: AC-2
- [x] **AC-3:** Given die Fehlerzeile zeigt den Satz für „BuHa gestört“ und die Seite ist sichtbar / When 30 Sekunden vergehen / Then fragt BuHa `/api/aufgaben` von selbst neu ab; antwortet der Dienst jetzt, erscheint die Liste und die Fehlerzeile ist weg. — Beleg: AC-3
- [x] **AC-4:** Given die Fehlerzeile zeigt „Kein Netz …“ / When das Netz zurückkommt (`online`), der Dienst aber noch nicht geantwortet hat / Then bleibt die Fehlerzeile sichtbar, bis die Antwort da ist; erst mit der Antwort erscheint die Liste und die Zeile verschwindet. — Beleg: AC-4
- [x] **AC-5:** Given `/api/aufgaben` antwortet 503 `merkliste` bzw. `/api/belege` 503 `archiv` / When die Ansicht geladen wird / Then steht wie bisher deren eigener Satz da und es gibt nach 61 Sekunden keine neue Anfrage (bisheriger Test `test_240_ac4…` bleibt grün); auf der Übergabe zeigt 503 `archiv` ebenfalls „Das Archiv ist gerade nicht erreichbar.“ — Beleg: AC-5
- [x] **AC-6:** Given ein Fehler beim Archivieren oder einem anderen Tipp ohne Netz / When die kurze Meldung erscheint / Then lautet sie wie bisher „Keine Verbindung.“ — Beleg: AC-6

## Dialog

### Runde 1
**Adversary:** Beweis je AC. Gezielter Lauf: test_oberflaeche -k "281 or 240" (24 passed, Chromium+WebKit), test_anmeldeseite -k "ac2 or ac10" + test_dienst Katalog (6 passed). Kein Gesamtlauf, laut Auftrag.
**Implementierer:** AC-1: ladeSatz liefert 'fehler.netz' bei status undefined, Test test_ac2_start_ohne_netz_zeigt_keine_verbindung prueft Satz, Knopf, Anmeldefeld hidden. AC-2: Status != undefined ohne bekanntes Wort -> 'fehler.dienst' (502 HTML, 503 ohne Wort, 503 datenbank belege, Tests test_281_ac2_*). AC-3: wiederPlanen plant bei bekannt()===undefined; test_281_ac3 (29 s nichts, 31 s Liste). AC-4: Loader blenden #fehler nicht mehr aus; test_281_ac4 mit aufgehaltener Antwort. AC-5: FEHLER_503 greift auf allen Ansichten; test_281_ac5 (belege, uebergabe) ohne Anfrage nach 61 s. AC-6: Tipp-Meldungen unveraendert (fehler.verbindung in anhangMeldung, Tests Zeilen 454-481 gruen).
Code reference: src/belege/web/app.js:1742

### Runde 2
**Adversary:** Gegenversuche am Code. (a) Alte Fehlerzeile bleibt beim Start eines neuen Ladens; wird sie bei Erfolg/401 sicher ausgeblendet? ansicht() (app.js:93-97) setzt #fehler hidden, alle Erfolgswege (135, 288, 1649) und anmeldungZeigen rufen ansicht -> ja. (b) Zweites `online` waehrend laufender Nachfrage: wiederLaden setzt netzFehlt=false, keine Doppelanfrage. (c) Sichtbarkeit: wiederLaden prueft visibilityState, Timer bei unsichtbarer Seite wird verworfen und per visibilitychange nicht neu geplant (Bestand aus #240, unveraendert). (d) 401 -> NichtAngemeldet vor ladeFehler, unveraendert. (e) FEHLER_503[fehler.fehler] mit Prototyp-Schluessel wie "constructor" liefert eine Funktion: leere Zeile, keine Nachfrage; nur bei feindlichem Antwortkoerper des eigenen Dienstes, Muster schon in entscheiden() (app.js:632).
**Implementierer:** Kein Bruch gefunden; (e) nur LOW.
Code reference: src/belege/texte_de.py:9

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle AC mit Test und Code belegt, Zielbestand gruen, kein Bruch. Hinweis LOW: Prototyp-Schluessel in FEHLER_503 (app.js:1742).

## Geprüfte Dateien

- sha256:7733bb2e87cf1028e1037619c780d2bb369b05446c3ffc95117b47c3fa30b455  src/belege/texte_de.py
- sha256:30018dd5b6237d8f76c57d9bf847b635c37f26d0374ff6f508287642262a2ddd  src/belege/web/app.js

## Prüfbasis

- base: fb50b47ac11df7bc4e935cc56b183dc03cb63861
- blob:04b690b9bc093eb88fb5e7b0cbf0bc90d690aa10  src/belege/texte_de.py
- blob:23117c9d030fe1aeeefa71c45d051cbdf8e8e305  src/belege/web/app.js
- fp:7d6cb5452dabf44c422d97f8c6deb42e6de69bd4beed4b04fdca3b49db123bf3  src/belege/texte_de.py
- fp:d7e72d3ef5b02e784e828b57accac090bc55bc710dd77083a2c40e3151ad6817  src/belege/web/app.js
