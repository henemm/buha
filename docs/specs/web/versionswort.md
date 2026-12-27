---
entity_id: versionswort
type: feature
created: 2026-12-27
updated: 2026-12-27
status: draft
version: "1.0"
workflow: versionswort
tags: [web, version, service-worker, hilfe, textkatalog]
---

# Web-App BuHa: Version mit Namen (Versionswort)

Issue: #236 (Nachbar: #237 „Auf Neueres prüfen“, nicht Teil dieser Spec). Workflow: `versionswort`. Baut auf ADR-0033 (Web-App baut auf den erprobten PWAs auf) auf; Vorbild ist Paulas `versionswort.py`.

## Approval

- [ ] Approved

## Purpose

Wer BuHa als installierte App benutzt, sieht nirgends, welche Fassung gerade läuft und ob die gemeldete „Neue Version“ wirklich eine andere ist. Jede Fassung bekommt deshalb einen merkbaren Namen aus zwei Wörtern (z. B. „Fuchs-Laterne“), der sich eindeutig aus dem Stand der App (`STAND_DER_APP`) ergibt. Er steht unten im Tastenkürzel-Blatt (Fassung, die man benutzt) und im Hinweis „Neue Version verfügbar“ (Fassung, die wartet).

## Source

- **File:** `src/belege/versionswort.py` (neu), `src/belege/dienst.py`, `src/belege/web/sw.js`, `src/belege/web/app.js`, `src/belege/web/index.html`, `src/belege/texte_de.py`
- **Identifier:** `versionswort.name(stand: str) -> str`, `dienst.helfer_quelltext`, neue Route `dienst.version`, `app.js` Abschnitt „Neue Version“ (`wartet`, `neueVersionZeigen`) und `hilfeZeigen`

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `dienst.STAND_DER_APP` (`_stand_der_app`) | function | Quelle des Worts: 16-stelliger Hex-Stand über `web/`-Dateien und `TEXTE` |
| `dienst.helfer_quelltext`, `sw.js` | module | setzt Stand und Wort in den Helfer ein; Nachrichten `kennung` (vorhanden) und `wort` (neu) |
| `texte_de.TEXTE` | module | neue Schlüssel `version.satz`, `version.zeile` (sichtbare Texte nur im Katalog) |
| #27, #61 (`webapp-neue-version-karte`) | spec | Hinweis `#neu`, `wartet()`; Verhalten bleibt bis auf den Satz unverändert |
| ADR-0033, Paulas `versionswort.py` | adr / Vorbild | Namensverfahren; die Wortlisten sind eigene, nicht Paulas |
| #237 | issue | Knopf „Auf Neueres prüfen“ gehört dorthin, nicht hierher |

Keine neuen Pakete, keine neuen Abhängigkeiten.

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/belege/versionswort.py` | CREATE | `name(stand)`, zwei feste Wortlisten, Docstring „Listen nach Auslieferung nie ändern oder umsortieren“ |
| `src/belege/dienst.py` | MODIFY | `helfer_quelltext` setzt zusätzlich `'__WORT__'` ein; freie Route `GET /api/version` → `{"wort": …}` |
| `src/belege/web/sw.js` | MODIFY | Konstante `WORT = '__WORT__'`; Nachricht `typ: 'wort'` antwortet wie `kennung` über den Port; kein Wortlaut im Helfer |
| `src/belege/web/app.js` | MODIFY | Wort der laufenden Fassung (steuernder Helfer, Rückfall `/api/version`) ins Blatt; Wort des wartenden Helfers (`wartet()`) in den Hinweis |
| `src/belege/web/index.html` | MODIFY | Zeile am Ende von `#hilfe` (Wort fett, Erklärsatz darunter); `#neuSatz` bleibt |
| `src/belege/texte_de.py` | MODIFY | `version.satz` = „{wort} · BuHa lädt dabei einmal neu.“, `version.zeile` = „So heißt die Version, die du gerade benutzt.“; `neu.satz` bleibt als Rückfall ohne Wort |
| `src/belege/web/app.css` | MODIFY | Gestaltung der Zeile im Blatt (wenige Zeilen) |
| `tests/test_versionswort.py` | CREATE | Listen, festes Beispiel, Eindeutigkeit |
| `tests/test_dienst.py` | MODIFY | gleicher Stand = gleiches Wort, `sw.js` enthält das Wort, `/api/version`, Stand ohne Phantom |
| `tests/test_oberflaeche.py` | MODIFY | Browser-Tests Chromium und WebKit; Fixture `buehne` setzt für „neue Fassung“ einen Hex-Stand (bisher `"probe-"+wort`, wäre kein gültiger Stand) |

### Estimated Changes

- Dateien: 10 (App-Code: 7). Grenze je Änderung: ±250 Zeilen, Funktionen höchstens 50 Zeilen.
- App-Code: ca. +120 Zeilen (Wortlisten je ca. 40 Wörter machen den größten Teil aus); Tests ca. +150.

## Implementation Details

**1. Verfahren (wie Paula).** `name(stand)`: die ersten 8 Hex-Zeichen von `stand` als Zahl `n`; `vorn = LISTE_VORN[n % len(LISTE_VORN)]`, `hinten = LISTE_HINTEN[(n // len(LISTE_VORN)) % len(LISTE_HINTEN)]`; Ergebnis `"vorn-hinten"`. Ein Stand, der nicht mit mindestens 8 Hex-Zeichen beginnt, ergibt `ValueError` (kein stilles Raten). Rein, ohne Zustand, ohne Uhr.

**2. Eigene Listen.** Zwei Listen mit je etwa 40 deutschen Wörtern (vorn Tiere, hinten Dinge, nur Buchstaben, keine Umlaute-Sonderfälle, damit der Name in jeder Schrift gleich aussieht), eigenständig erfunden, nicht von Paula kopiert. Sie sind nach der ersten Auslieferung festgeschrieben: Eine Änderung oder Umsortierung würde allen Fassungen neue Namen geben und alte Hinweise irreführend machen. Das steht im Docstring und wird durch den Test mit festem Beispiel (fester Stand → festes Wort) und die Längen der Listen abgesichert. Der Name ist ein Eigenname und wird nie übersetzt; er steht nie fest in `app.js` oder `sw.js`.

**3. Quelle des Worts: der Dienst (Entscheidung Tech Lead).** `helfer_quelltext()` ersetzt neben `'__KENNUNG__'` auch `'__WORT__'` durch `json.dumps(versionswort.name(STAND_DER_APP))`; es wird bei jedem Abruf aus dem aktuellen Stand berechnet (wie bisher, damit Tests eine neue Fassung vorspielen können). Begründung: Der Helfer trägt Stand und Wort dann fest in sich; der Helfer, der wartet, kennt sein Wort schon, bevor er übernommen ist, und die Seite braucht kein Netz und keine Wortliste. Verworfen: Wort im Browser aus dem Stand berechnen (Listen ein zweites Mal in JavaScript, zwei Wahrheiten); Wort in `TEXTE` (STAND hängt von `TEXTE` ab, Zirkel, und jede Listenänderung wäre ein Phantom-Update). Die Ausgabe von `sw.js` bleibt bei gleichem Stand byteweise gleich, denn das Wort folgt nur aus dem Stand.

**4. Abfrage in der Seite.** `sw.js` antwortet auf `{typ: 'wort'}` wie auf `kennung` über `e.ports[0]`. `app.js` fragt (a) für das Blatt `navigator.serviceWorker.controller` (die laufende Fassung) und (b) für den Hinweis `wartet()` (der wartende Helfer, Zustand `installed`, wie in #61). Antwortet der Helfer nicht binnen 1,5 s oder fehlt er (kein Service Worker, erste Seite vor der Übernahme, Browser ohne Unterstützung), fragt die Seite den freien Weg `GET /api/version` (`{"wort": …}`, `Cache-Control: no-store`, ohne Anmeldung, kein Datum, kein Stand im Klartext) und nimmt dessen Wort für die laufende Fassung. Ohne jedes Wort bleibt die Zeile im Blatt verborgen und der Hinweis zeigt den alten Satz (`neu.satz`); es entsteht nie ein leeres „·“. Fehler beim Abfragen werden verschluckt, die App läuft weiter.

**5. Anzeige (Ort C, freigegeben).** Blatt `#hilfe`, unten über dem Schalter oder darunter: das Wort fett, darunter „So heißt die Version, die du gerade benutzt.“. Kein Datum. Der Hinweis `#neu` behält den Titel „Neue Version verfügbar“; der Satz lautet „‹Wort› · BuHa lädt dabei einmal neu.“, das Wort ist das der **neuen** (wartenden) Fassung. Beides wird beim Öffnen des Blatts bzw. in `neueVersionZeigen()` gesetzt. Der Knopf „Auf Neueres prüfen“ gehört zu #237.

**6. Kein Phantom-Update.** `STAND_DER_APP` bleibt unverändert definiert (Dateien in `web/` und `TEXTE`). Die neue Python-Datei `versionswort.py` und die Route ändern ihn nicht; die geänderten Web-Dateien und neuen Katalogtexte ändern ihn einmalig (gewollt, das ist die Auslieferung dieser Funktion). Ein Test belegt: Stand ändert sich nicht, wenn nur eine Datei außerhalb von `web/` und `TEXTE` geändert wird.

**7. Datenschutz und Öffentlichkeit.** Das Wort verrät nichts außer der Fassung. Das Projekt ist öffentlich; Beispiele in Tests sind erfundene Stände.

## Test Plan

### Automated Tests (TDD RED)

Alle Tests zuerst rot. Aufruf Unit: `.venv/bin/python -m pytest tests/test_versionswort.py tests/test_dienst.py -q`; Browser: `.venv/bin/python -m pytest tests/test_oberflaeche.py -q -k versionswort` (Chromium und WebKit).

- [ ] Test 1: GIVEN der feste Stand `0123456789abcdef` WHEN `name` aufgerufen wird THEN kommt der festgeschriebene Name (im Test als Literal) heraus; zweimal aufgerufen, gleiches Wort.
- [ ] Test 2: GIVEN die beiden Listen WHEN geprüft THEN haben sie festgelegte Längen (Literal), enthalten keine Duplikate und nur Buchstaben, und die Kombinationen sind eindeutig je Paar.
- [ ] Test 3: GIVEN ein Stand ohne Hex-Zeichen oder kürzer als 8 Zeichen WHEN `name` aufgerufen wird THEN `ValueError`.
- [ ] Test 4: GIVEN zwei Stände mit gleichen ersten 8 Zeichen WHEN verglichen THEN gleiches Wort; zwei Stände mit anderem Anfang → in der Stichprobe von 200 Ständen kein Zusammenfall über den erwarteten Rahmen (es genügt: nicht alle gleich).
- [ ] Test 5: GIVEN der Dienst WHEN `GET /sw.js` THEN steht `json.dumps(name(STAND_DER_APP))` im Text, `__WORT__` nicht mehr; zwei Abrufe mit gleichem Stand liefern byteweise gleichen Text.
- [ ] Test 6: GIVEN `STAND_DER_APP` wird per `monkeypatch` auf einen anderen Hex-Stand gesetzt WHEN `GET /sw.js` THEN steht das Wort des neuen Standes im Text.
- [ ] Test 7: GIVEN ein nicht angemeldeter Aufruf WHEN `GET /api/version` THEN 200, `{"wort": name(STAND_DER_APP)}` ohne weitere Felder, `Cache-Control: no-store`.
- [ ] Test 8: GIVEN der Stand vor und nach Anlage einer Datei außerhalb von `web/` WHEN `_stand_der_app()` THEN unverändert; GIVEN ein neuer Katalogschlüssel THEN ändert er sich (gewollt).
- [ ] Test 9: GIVEN `sw.js` und `app.js` im Quelltext WHEN nach Wörtern der Liste gesucht wird THEN kommt kein Wort der Listen als fester Text vor (kein festes Wort).
- [ ] Test 10: GIVEN die laufende Fassung in Chromium und in WebKit WHEN das Tastenkürzel-Blatt geöffnet wird THEN steht das Wort der laufenden Fassung fett unten, darunter „So heißt die Version, die du gerade benutzt.“.
- [ ] Test 11: GIVEN eine neue Fassung wird ausgeliefert (anderer Hex-Stand, Probe in `app.css`) WHEN der Hinweis erscheint THEN steht darin das Wort der neuen Fassung, nicht das der alten, mit „· BuHa lädt dabei einmal neu.“; das Blatt zeigt weiter das Wort der laufenden (alten) Fassung.
- [ ] Test 12: GIVEN nach „Aktualisieren“ lädt die Seite neu WHEN das Blatt geöffnet wird THEN zeigt es das Wort der neuen Fassung.
- [ ] Test 13: GIVEN der Browser ohne Service Worker (Rückfall) WHEN das Blatt geöffnet wird THEN kommt das Wort über `/api/version` und gleicht dem der laufenden Fassung.
- [ ] Test 14: GIVEN die gesamte bestehende Suite (Chromium und WebKit) WHEN sie läuft THEN bleibt sie grün; die Prüfung des Katalogs auf Wortlaut in `sw.js` (#27 AC-13) bleibt grün.

## Expected Behavior

- **Input:** Stand der App (`STAND_DER_APP`), Nachrichten `kennung`/`wort` an den Helfer, `GET /api/version`.
- **Output:** Das Wort steht im Blatt (laufende Fassung) und im Hinweis (neue Fassung). Es ist zu gleichem Stand immer gleich und zu verschiedenem Stand in der Regel verschieden.
- **Side effects:** Keine. Kein neues Speicherfeld (nichts in `localStorage`, Datenbank oder Cache), keine neue Abhängigkeit, kein Archivzugriff.

## Known Limitations

- Zwei verschiedene Stände können dasselbe Wort bekommen (nur 8 Hex-Zeichen und begrenzte Listen); bei etwa 1600 Kombinationen selten, und der Hinweis erscheint trotzdem, wenn eine andere Fassung wartet. Das Wort ist eine Merkhilfe, kein Beweis.
- Bei der allerersten Seite vor der Übernahme durch den Helfer kommt das Wort über den Rückfall `/api/version`; hat der Dienst in diesem Augenblick schon eine neuere Fassung, kann das Wort kurz vorauseilen. Praktisch folgt die Seite sofort dem Helfer.
- Die Wortlisten sind nach Auslieferung unveränderlich; Erweiterung nur ans Ende einer Liste ist ebenfalls verboten, weil sich die Zuordnung verschiebt. Wer mehr braucht, legt eine dritte Liste mit eigener Entscheidung an.

## Risiken

- **Phantom-Updates:** Ein Wort im Katalog oder ein sich änderndes Skript würde den Stand mitziehen und Hinweise ohne neue Fassung auslösen. Gegenmaßnahme: Wort nur in `versionswort.py`, Test 8 und 5.
- **Helfer antwortet nicht** (Browser beendet ihn, WebKit): Zeitgrenze und Rückfall `/api/version`; Hinweis fällt auf `neu.satz` zurück.
- **Falsches Wort im Hinweis** (Wort der alten statt der neuen Fassung): Test 11 prüft ausdrücklich beide Wörter.
- **Zwei Wahrheiten für die Listen:** vermieden, es gibt nur die Python-Datei.

## Nicht-Ziele

- Knopf „Auf Neueres prüfen“ (#237).
- Datum, Stand im Klartext oder Änderungsliste („Was ist neu“).
- Übersetzung oder Anpassung des Namens je Sprache.
- Änderung des Verfahrens, wann ein Hinweis erscheint (#27, #61).

## Acceptance Criteria

- **AC-1:** Given der feste Stand `0123456789abcdef` / When `versionswort.name` aufgerufen wird / Then kommt immer derselbe festgeschriebene Name der Form „Vorn-Hinten“ heraus, und derselbe Stand ergibt in jedem Lauf dasselbe Wort.
  - Test: tests/test_versionswort.py::test_ac1_festes_beispiel
- **AC-2:** Given die beiden Wortlisten / When sie geprüft werden / Then haben sie die festgelegte Länge, enthalten keine Duplikate und nur Buchstaben, und ein Stand ohne mindestens 8 Hex-Zeichen ergibt `ValueError`.
  - Test: tests/test_versionswort.py::test_ac2_listen_fest_und_eindeutig
  - Test: tests/test_versionswort.py::test_ac2_ungueltiger_stand
- **AC-3:** Given der Dienst mit seinem Stand / When `sw.js` abgerufen wird / Then enthält der Text das Wort zu diesem Stand und keinen Platzhalter mehr, zwei Abrufe mit gleichem Stand sind byteweise gleich, und ein anderer Stand ergibt das Wort des anderen Standes.
  - Test: tests/test_dienst.py::test_versionswort_sw_js_enthaelt_wort
  - Test: tests/test_dienst.py::test_versionswort_sw_js_gleicher_stand_gleicher_text
- **AC-4:** Given ein Aufruf ohne Anmeldung / When `GET /api/version` kommt / Then antwortet der Dienst 200 mit genau `{"wort": …}` zum aktuellen Stand und `Cache-Control: no-store`.
  - Test: tests/test_dienst.py::test_versionswort_api_version
- **AC-5:** Given eine Änderung außerhalb von `web/` und `TEXTE` (etwa eine neue Python-Datei) / When der Stand der App berechnet wird / Then bleibt er gleich (kein Phantom-Update), und das Wort steht nirgends im Textkatalog oder fest in `app.js` und `sw.js`.
  - Test: tests/test_dienst.py::test_versionswort_kein_phantom_update
  - Test: tests/test_dienst.py::test_versionswort_kein_festes_wort_in_web
- **AC-6:** Given die laufende Fassung in Chromium und in WebKit / When das Tastenkürzel-Blatt geöffnet wird / Then steht unten das Wort der laufenden Fassung fett und darunter „So heißt die Version, die du gerade benutzt.“, ohne Datum.
  - Test: tests/test_oberflaeche.py::test_versionswort_blatt_zeigt_laufende_fassung
- **AC-7:** Given eine neue, vollständig geladene Fassung wartet / When der Hinweis „Neue Version verfügbar“ erscheint / Then lautet sein Satz „‹Wort der neuen Fassung› · BuHa lädt dabei einmal neu.“, das Wort unterscheidet sich vom Wort im Blatt, und der Titel ist unverändert.
  - Test: tests/test_oberflaeche.py::test_versionswort_hinweis_zeigt_neue_fassung
- **AC-8:** Given die Seite wurde nach „Aktualisieren“ neu geladen / When das Blatt geöffnet wird / Then zeigt es das Wort der neuen Fassung, und es gibt keinen Hinweis mehr.
  - Test: tests/test_oberflaeche.py::test_versionswort_nach_aktualisieren
- **AC-9:** Given ein Browser ohne Service Worker oder ein Helfer, der nicht antwortet / When das Blatt geöffnet wird / Then kommt das Wort über `/api/version`; ohne jedes Wort bleibt die Zeile verborgen und der Hinweis zeigt `neu.satz` ohne „·“.
  - Test: tests/test_oberflaeche.py::test_versionswort_rueckfall_ohne_helfer
- **AC-10:** Given die bestehende Testsuite / When sie nach der Änderung läuft / Then ist sie grün (Chromium und WebKit), einschließlich der Prüfung, dass `sw.js` keinen Katalogwortlaut enthält.
  - Test: tests/test_dienst.py, tests/test_oberflaeche.py (ganzer Lauf)
- **AC-11 (nachgelagert):** Given die ausgelieferte Fassung auf dem Server / When das Blatt in der installierten App geöffnet wird / Then zeigt es dasselbe Wort wie `curl https://buha.example.com/api/version`. Nachweis durch Claude im Browser, Beleg im Issue.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Kleine Ergänzung im Rahmen von ADR-0033 (Muster aus Paulas PWA). Wort aus dem Stand im Dienst, nicht im Textkatalog (Zirkel mit dem Stand) und nicht doppelt in JavaScript; keine neue Abhängigkeit, kein neues Speicherfeld.

## Changelog

- 2026-12-27: Initial spec created

## Definition of Done

- Alle neuen Tests waren zuerst rot und sind grün; ganzer Testlauf grün (einschließlich Chromium und WebKit), CI grün.
- App-Code innerhalb der Grenzen (höchstens 5 Dateien Kernänderung plus Gestaltung, Funktionen ≤ 50 Zeilen); Wortlisten nach der Auslieferung unverändert (fest verdrahtetes Beispiel im Test).
- Die App wurde im Browser als Nutzer durchgespielt: Wort im Tastenkürzel-Blatt, Wort der neuen Fassung im Hinweis.
- Auf dem Server ausgeliefert und eingeschaltet (AC-11 nachgelagert, Beleg per `workflow.py nachweis`).
- Keine echten Belegdaten in Code, Tests, Doku oder Issue; Issue #236 aktualisiert.
