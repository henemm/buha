# Adversary Dialog — versionswort
Spec: docs/specs/web/versionswort.md
Datum: 2026-12-27 18:11

## Checkliste
- [x] **Input:** Stand der App (`STAND_DER_APP`), Nachrichten `kennung`/`wort` an den Helfer, `GET /api/version`. — Beleg: /api/version ist @frei
- [x] **Output:** Das Wort steht im Blatt (laufende Fassung) und im Hinweis (neue Fassung). Es ist zu gleichem Stand immer gleich und zu verschiedenem Stand in der Regel verschieden. — Beleg: Tests 7250-7320 prüfen laufende Fassung, Hinweis mit neuem Wort
- [x] **Side effects:** Keine. Kein neues Speicherfeld (nichts in `localStorage`, Datenbank oder Cache), keine neue Abhängigkeit, kein Archivzugriff. — Beleg: kein innerHTML
- [x] **AC-1:** Given der feste Stand `0123456789abcdef` / When `versionswort.name` aufgerufen wird / Then kommt immer derselbe festgeschriebene Name der Form „Vorn-Hinten“ heraus, und derselbe Stand ergibt in jedem Lauf dasselbe Wort. — Beleg: name("0123456789abcdef")=Fuchs-Laterne
- [x] **AC-2:** Given die beiden Wortlisten / When sie geprüft werden / Then haben sie die festgelegte Länge, enthalten keine Duplikate und nur Buchstaben, und ein Stand ohne mindestens 8 Hex-Zeichen ergibt `ValueError`. — Beleg: ergeben ValueError
- [x] **AC-3:** Given der Dienst mit seinem Stand / When `sw.js` abgerufen wird / Then enthält der Text das Wort zu diesem Stand und keinen Platzhalter mehr, zwei Abrufe mit gleichem Stand sind byteweise gleich, und ein anderer Stand ergibt das Wort des anderen Standes. — Beleg: kein __WORT__ mehr, Wort genau 1x enthalten
- [x] **AC-4:** Given ein Aufruf ohne Anmeldung / When `GET /api/version` kommt / Then antwortet der Dienst 200 mit genau `{"wort": …}` zum aktuellen Stand und `Cache-Control: no-store`. — Beleg: no-store (Test test_versionswort_api_version)
- [x] **AC-5:** Given eine Änderung außerhalb von `web/` und `TEXTE` (etwa eine neue Python-Datei) / When der Stand der App berechnet wird / Then bleibt er gleich (kein Phantom-Update), und das Wort steht nirgends im Textkatalog oder fest in `app.js` und `sw.js`. — Beleg: Phantom: Test mit Datei außerhalb web/ und Katalog
- [x] **AC-6:** Given die laufende Fassung in Chromium und in WebKit / When das Tastenkürzel-Blatt geöffnet wird / Then steht unten das Wort der laufenden Fassung fett und darunter „So heißt die Version, die du gerade benutzt.“, ohne Datum. — Beleg: Fixtures chromium+webkit parametriert
- [x] **AC-7:** Given eine neue, vollständig geladene Fassung wartet / When der Hinweis „Neue Version verfügbar“ erscheint / Then lautet sein Satz „‹Wort der neuen Fassung› · BuHa lädt dabei einmal neu.“, das Wort unterscheidet sich vom Wort im Blatt, und der Titel ist unverändert. — Beleg: Hinweis mit neuem Wort
- [x] **AC-8:** Given die Seite wurde nach „Aktualisieren“ neu geladen / When das Blatt geöffnet wird / Then zeigt es das Wort der neuen Fassung, und es gibt keinen Hinweis mehr. — Beleg: nach Aktualisieren
- [x] **AC-9:** Given ein Browser ohne Service Worker oder ein Helfer, der nicht antwortet / When das Blatt geöffnet wird / Then kommt das Wort über `/api/version`; ohne jedes Wort bleibt die Zeile verborgen und der Hinweis zeigt `neu.satz` ohne „·“. — Beleg: fällt auf neu.satz zurück
- [x] **AC-10:** Given die bestehende Testsuite / When sie nach der Änderung läuft / Then ist sie grün (Chromium und WebKit), einschließlich der Prüfung, dass `sw.js` keinen Katalogwortlaut enthält. — Beleg: 1247 passed, 1 skipped
- [ ] **AC-11 (nachgelagert):** Given die ausgelieferte Fassung auf dem Server / When das Blatt in der installierten App geöffnet wird / Then zeigt es dasselbe Wort wie `curl https://buha.example.com/api/version`. Nachweis durch Claude im Browser, Beleg im Issue. — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Beweis für AC-1..5: Verfahren, Listen, sw.js, /api/version, Phantom-Update. Randfälle Stand ungültig, leer, Zeilenumbruch.
**Implementierer:** pytest tests/test_versionswort.py tests/test_dienst.py: 567 passed. name("0123456789abcdef")=Fuchs-Laterne; "", "xyz", "0123456", " 0123456789", "0123456\n" ergeben ValueError (re.match mit 8 Zeichen). helfer_quelltext: kein __WORT__ mehr, Wort genau 1x enthalten; /api/version ist @frei, _json, no-store (Test test_versionswort_api_version). Phantom: Test mit Datei außerhalb web/ und Katalog.
Code reference: src/belege/versionswort.py:26
Code reference: src/belege/dienst.py:1763
Code reference: tests/test_dienst.py:6232
Code reference: tests/test_versionswort.py:10

### Runde 2
**Adversary:** Browser-Punkte AC-6..9 ohne Browserlauf (Sperre bis 18:45): statisch prüfen, XSS, Cache, Timeout, Race.
**Implementierer:** Vorhandener Lauf green-targeted-mit-browser.txt (18:09, nach letzter Codeänderung 17:56): 1247 passed, 1 skipped (vorhandenes WebKit-PDF-Skip, test_oberflaeche.py:2780); Fixtures chromium+webkit parametriert. app.js setzt Wort nur per textContent (#versionWort, #neuSatz), kein innerHTML; ohne Wort bleibt #version hidden, Hinweis fällt auf neu.satz zurück; Timeout 1500 ms; /api/version geht im sw.js ungecacht ins Netz (sw.js:70). Tests 7250-7320 prüfen laufende Fassung, Hinweis mit neuem Wort, nach Aktualisieren, Rückfall und Abbruch ohne Wort. Restrisiken: überlappende Abfragen (Blatt mehrfach schnell öffnen) können in Reihenfolge ankommen, aber dasselbe Wort; Wort der laufenden Fassung per Rückfall kann vorauseilen (in Known Limitations). AC-11 nachgelagert, nicht Teil dieser Prüfung.
Code reference: src/belege/web/app.js:1707
Code reference: src/belege/web/sw.js:53
Code reference: src/belege/web/index.html:286
Code reference: src/belege/texte_de.py:12
Code reference: src/belege/web/app.css:195
Code reference: tests/test_oberflaeche.py:7250

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Unit-Tests grün (567), Browserlauf vom 18:09 nach letzter Codeänderung grün; Randfälle und XSS statisch geprüft. Browsertests nicht neu ausgeführt (Sperre). AC-11 nachgelagert.

## Geprüfte Dateien

- sha256:3229b95af6f2b13ec17445a634602c8e21ad8043836ff598c40416863ae486d1  src/belege/dienst.py
- sha256:b2904d0709fd3c8d3f08df3d2afd002fcd20264807b768cea6412c79c978215f  src/belege/texte_de.py
- sha256:d2652ab6dc599c41425890eae19e30749b6adff9c0c011297103e851a75e0f1f  src/belege/versionswort.py
- sha256:9a8185cc3a23024afca2a72ac3629af86456e6755e9aac4e9e130d61947d4784  src/belege/web/app.css
- sha256:740a24dabe9b1e17252f0d81d805bf9e8ae2f636d2d0b54a96ac752e6126dc23  src/belege/web/app.js
- sha256:f2b871fc00a799127cca78fb373b22ca5f0c46784d18206bab82b668ad1dbbf0  src/belege/web/index.html
- sha256:5e189a218ebc131732fbec592fb6779c0346dbf886f9bab6533014da75eae2b9  src/belege/web/sw.js
- sha256:5f5c7c9d16313d1298739d1410692c7bc36dea644fac63194f213eac5f29a7b9  tests/test_dienst.py
- sha256:b3dfbb6bf6e7331f9ed242b581038e0ba14bb76342dff0c16735538ae1953c54  tests/test_oberflaeche.py
- sha256:8300d7e8b4d000fc4d509b68f533429195a083182f482d7275cd4e0bc4b67b58  tests/test_versionswort.py

## Prüfbasis

- base: 185cd75e978b096807cfc8c5c1a6ebce9785406b
- blob:de111745e42581d8b2caf20b8b85d89dbcc96350  src/belege/dienst.py
- blob:1595bdab39533e0431360f32cda2d7aa4136b1ef  src/belege/texte_de.py
- blob:b76bd5f5284d1e7517574a8f53b2744888083f94  src/belege/versionswort.py
- blob:fa35ccc31b749cf6f842aa75b0f9860c661cefe1  src/belege/web/app.css
- blob:3db23bf823a573783f950e9c09a989d387104fd2  src/belege/web/app.js
- blob:258665919e310b914ba8932d19b2723cde8f074a  src/belege/web/index.html
- blob:50c29c3de4046a4e00707bff335942bd5d648833  src/belege/web/sw.js
- blob:cdae2c65c31e71586e7d74056c4df27786f403c3  tests/test_dienst.py
- blob:50701c79425b828e318a44979da43b295abab0bf  tests/test_oberflaeche.py
- blob:111c5f5a6c633cc41e56c060f594254431c1b076  tests/test_versionswort.py
- fp:1b7337aa47fc72869987db363d6352b841a0ffc6860a75bc7fe60bf42fb8a65e  src/belege/dienst.py
- fp:6bced62151373a3dc1ec0d9492e9dbe52a85c8bcf1682b9ae44b84cb68ef5797  src/belege/texte_de.py
- fp:31c849ee6bb05377f7cfabd1d9a70c63f6097e015ed2c4f4f4c068ee10e3619d  src/belege/versionswort.py
- fp:35bb0923781d66b4096cdcb2676683a7361a52676227dc8a833a2d0628e4cad6  src/belege/web/app.css
- fp:117a4b1e9b0f6a2d53b9e5690ac084d0213bc0653dd1b1ea6df6513d778b16cd  src/belege/web/app.js
- fp:07021ff17d77535cddc850f96f790fdb9814fcc65cecf677de488691a2392cb1  src/belege/web/index.html
- fp:265906438d20118faee9bb2dc12b97403b76ed331ed7c3225f3056dffc5265d4  src/belege/web/sw.js
- fp:6c99bd29891dff8303b81f6cbbfe18a21aea042918561649e78e1430caae553d  tests/test_dienst.py
- fp:7b2d66635c3f3f3d72dde43017ad443f2f5d9e41f2aac3c75f1cc1c2a0c77db4  tests/test_oberflaeche.py
- fp:1d2f97ccb2e824e1df623c099bd77ef2ce0e124f8c3d253641a2c6f20426060b  tests/test_versionswort.py
