# Adversary Dialog — versionswort
Spec: docs/specs/web/versionswort.md
Datum: 2026-12-27 18:50

## Checkliste
- [x] **Input:** Stand der App (`STAND_DER_APP`), Nachrichten `kennung`/`wort` an den Helfer, `GET /api/version`. — Beleg: sw.js (WORT + Nachricht 'wort')
- [x] **Output:** Das Wort steht im Blatt (laufende Fassung) und im Hinweis (neue Fassung). Es ist zu gleichem Stand immer gleich und zu verschiedenem Stand in der Regel verschieden. — Beleg: gitleaks SUCCESS, test SUCCESS (volle Suite mit Chromium+WebKit
- [x] **Side effects:** Keine. Kein neues Speicherfeld (nichts in `localStorage`, Datenbank oder Cache), keine neue Abhängigkeit, kein Archivzugriff. — Beleg: Keine Zeilen aus #242/#244 entfernt
- [x] **AC-1:** Given der feste Stand `0123456789abcdef` / When `versionswort.name` aufgerufen wird / Then kommt immer derselbe festgeschriebene Name der Form „Vorn-Hinten“ heraus, und derselbe Stand ergibt in jedem Lauf dasselbe Wort. — Beleg: 2437 passed, 2 skipped, 0 failed
- [x] **AC-2:** Given die beiden Wortlisten / When sie geprüft werden / Then haben sie die festgelegte Länge, enthalten keine Duplikate und nur Buchstaben, und ein Stand ohne mindestens 8 Hex-Zeichen ergibt `ValueError`. — Beleg: 2437 passed, 2 skipped, 0 failed
- [x] **AC-3:** Given der Dienst mit seinem Stand / When `sw.js` abgerufen wird / Then enthält der Text das Wort zu diesem Stand und keinen Platzhalter mehr, zwei Abrufe mit gleichem Stand sind byteweise gleich, und ein anderer Stand ergibt das Wort des anderen Standes. — Beleg: 2437 passed, 2 skipped, 0 failed
- [x] **AC-4:** Given ein Aufruf ohne Anmeldung / When `GET /api/version` kommt / Then antwortet der Dienst 200 mit genau `{"wort": …}` zum aktuellen Stand und `Cache-Control: no-store`. — Beleg: 2437 passed, 2 skipped, 0 failed
- [x] **AC-5:** Given eine Änderung außerhalb von `web/` und `TEXTE` (etwa eine neue Python-Datei) / When der Stand der App berechnet wird / Then bleibt er gleich (kein Phantom-Update), und das Wort steht nirgends im Textkatalog oder fest in `app.js` und `sw.js`. — Beleg: 2437 passed, 2 skipped, 0 failed
- [x] **AC-6:** Given die laufende Fassung in Chromium und in WebKit / When das Tastenkürzel-Blatt geöffnet wird / Then steht unten das Wort der laufenden Fassung fett und darunter „So heißt die Version, die du gerade benutzt.“, ohne Datum. — Beleg: gitleaks SUCCESS, test SUCCESS (volle Suite mit Chromium+WebKit
- [x] **AC-7:** Given eine neue, vollständig geladene Fassung wartet / When der Hinweis „Neue Version verfügbar“ erscheint / Then lautet sein Satz „‹Wort der neuen Fassung› · BuHa lädt dabei einmal neu.“, das Wort unterscheidet sich vom Wort im Blatt, und der Titel ist unverändert. — Beleg: gitleaks SUCCESS, test SUCCESS (volle Suite mit Chromium+WebKit
- [x] **AC-8:** Given die Seite wurde nach „Aktualisieren“ neu geladen / When das Blatt geöffnet wird / Then zeigt es das Wort der neuen Fassung, und es gibt keinen Hinweis mehr. — Beleg: gitleaks SUCCESS, test SUCCESS (volle Suite mit Chromium+WebKit
- [x] **AC-9:** Given ein Browser ohne Service Worker oder ein Helfer, der nicht antwortet / When das Blatt geöffnet wird / Then kommt das Wort über `/api/version`; ohne jedes Wort bleibt die Zeile verborgen und der Hinweis zeigt `neu.satz` ohne „·“. — Beleg: gitleaks SUCCESS, test SUCCESS (volle Suite mit Chromium+WebKit
- [x] **AC-10:** Given die bestehende Testsuite / When sie nach der Änderung läuft / Then ist sie grün (Chromium und WebKit), einschließlich der Prüfung, dass `sw.js` keinen Katalogwortlaut enthält. — Beleg: gitleaks SUCCESS, test SUCCESS (volle Suite mit Chromium+WebKit
- [ ] **AC-11 (nachgelagert):** Given die ausgelieferte Fassung auf dem Server / When das Blatt in der installierten App geöffnet wird / Then zeigt es dasselbe Wort wie `curl https://buha.example.com/api/version`. Nachweis durch Claude im Browser, Beleg im Issue. — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Nachpruefung nach Aufsetzen auf origin/main (76ed721, ist Vorfahre von HEAD). Beweise: kein Verlust von #242/#244 in dienst.py, app.js, sw.js, app.css; Versionswort intakt; alle Punkte belegt.
**Implementierer/Beleg:** git diff origin/main fuer src/ zeigt nur additive Aenderungen: dienst.py (Import versionswort, helfer_quelltext ersetzt zusaetzlich '__WORT__', neue freie Route /api/version), texte_de.py (+2 Schluessel), app.js (nur 1 entfernte Zeile: die alte neueVersionZeigen, ersetzt), sw.js (WORT + Nachricht 'wort'), app.css (+3 Zeilen), index.html (+1 Zeile). Keine Zeilen aus #242/#244 entfernt.
Tests ohne Browser (4 Dateien ignoriert, henemm-infra#1019): 2437 passed, 2 skipped, 0 failed; enthaelt tests/test_versionswort.py (AC-1, AC-2), test_dienst.py (AC-3 sw.js Wort/Byte-Gleichheit/anderer Stand, AC-4 /api/version, AC-5 kein Phantom-Update und kein festes Wort in web/), test_anmeldung.py (FREI enthaelt /api/version).
Browser-Punkte AC-6 bis AC-10: nur in tests/test_oberflaeche.py (+100 Zeilen), lokal nicht ausgefuehrt (Verbot). CI PR 258: gitleaks und test noch pending, daher kein Browserbeleg heute; Code gelesen: app.js helferWort (Zeitlimit 1,5 s, Rueckfall null), laufendesWort (Rueckfall /api/version), versionZeigen (Zeile hidden ohne Wort), neueVersionZeigen (Satz version.satz bzw. neu.satz ohne Punkt). Entspricht AC-6/7/9. AC-8 folgt aus Neuladen plus versionZeigen. AC-11 nachgelagert.
Code reference: src/belege/dienst.py:1779
Code reference: src/belege/texte_de.py:12
Code reference: src/belege/versionswort.py:28
Code reference: src/belege/web/app.js:1711
Code reference: src/belege/web/sw.js:53

### Runde 2
**Adversary:** Nachrunde auf HEAD 5cbaa77. Beweis verlangt: (a) CI gruen fuer genau diesen Commit, (b) holen()-Umstellung korrekt, 401/Fehler geschluckt, (c) #239-Aenderungen nicht verloren, (d) src additiv.
**Implementierer:** (a) gh pr view versionswort-236: headRefOid=5cbaa774120f44b5a0cb6bf223bca93bfe9c20e1 = HEAD; gitleaks SUCCESS, test SUCCESS (volle Suite mit Chromium+WebKit, nicht lokal ausgefuehrt, henemm-infra#1019). Das deckt Output, AC-6, AC-7, AC-8, AC-9, AC-10 (Browsertests in tests/test_oberflaeche.py).
(b) app.js laufendesWort: try { return (await holen('/api/version')).wort || null; } catch { return null; } - holen wirft bei 401 NichtAngemeldet und bei Nicht-2xx/Netz/Zeitgrenze Error; beides faengt das catch, Zeile bleibt verborgen (versionZeigen hidden = !wort). helferWort hat 1,5 s Zeitlimit und Rueckfall null.
(c) git diff origin/main...HEAD -- src: 90 Zeilen hinzu, 4 entfernt; die 4 entfernten sind nur die ersetzte Zeile neueVersionZeigen, der Kommentar in sw.js und die alte helfer_quelltext-Docstring. anfrage/holen/senden (app.js:14-38) unveraendert vorhanden. 
(d) origin/main ist inzwischen 476da48 (#246, nur zuordnung.py und test_zuordnung.py); HEAD liegt dahinter, git merge-tree meldet sauberen Merge, keine Beruehrung der Versionswort-Dateien. Kein Befund, nur Hinweis: vor Zusammenfuehrung ggf. nachziehen.
Lokal ohne Browser: pytest tests/test_versionswort.py tests/test_dienst.py tests/test_anmeldung.py = 644 passed (Hauptlauf des Aufrufers: 2498 passed).
Code reference: src/belege/web/app.js:1740

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**AMBIGUOUS**

Merge und Nicht-Browser-Teile bewiesen (2437 passed, 0 failed). Browser-Punkte AC-6 bis AC-10 sind lokal verboten und in der CI (PR 258) noch pending; ohne gruene CI kein VERIFIED. Nach gruener CI gilt VERIFIED.

## Geprüfte Dateien

- sha256:e4a915f548cf50f6f573f0431b1a878d63600499f44f1e28baca050aff14056c  src/belege/dienst.py
- sha256:9d36d9202628333090f18dc9ab7c9b5446411e8801df9cbe36123744d933ccac  src/belege/texte_de.py
- sha256:d2652ab6dc599c41425890eae19e30749b6adff9c0c011297103e851a75e0f1f  src/belege/versionswort.py
- sha256:c72fa543c4cf458ad3680bc2a51adff31f8be3fbe4dc9f41171e81f5466da31e  src/belege/web/app.js
- sha256:d90fc166753c31f26a1cdc7933b6e0b5302b7e3ad51167e9f039736f0f3c8063  src/belege/web/sw.js

## Prüfbasis

- base: 76ed721c6421107bef4f564c7917860dc9775690
- blob:5e2e26b9fd1bb5250f5daed155e7423b23865e89  src/belege/dienst.py
- blob:5a233a6ba44d010d1407b4aca2ac65dded2f5cf4  src/belege/texte_de.py
- blob:b76bd5f5284d1e7517574a8f53b2744888083f94  src/belege/versionswort.py
- blob:7ed82cffad491c3020434a6a61a1d9bfa45d1836  src/belege/web/app.js
- blob:abf192f3d8ea5f185b1307ab66a8bea4d73c6f5e  src/belege/web/sw.js
- fp:5fad947e32420f81aeb2701dafa7741ce146089fef9e06bf7e98f11c6176ae29  src/belege/dienst.py
- fp:6bced62151373a3dc1ec0d9492e9dbe52a85c8bcf1682b9ae44b84cb68ef5797  src/belege/texte_de.py
- fp:31c849ee6bb05377f7cfabd1d9a70c63f6097e015ed2c4f4f4c068ee10e3619d  src/belege/versionswort.py
- fp:117a4b1e9b0f6a2d53b9e5690ac084d0213bc0653dd1b1ea6df6513d778b16cd  src/belege/web/app.js
- fp:265906438d20118faee9bb2dc12b97403b76ed331ed7c3225f3056dffc5265d4  src/belege/web/sw.js

## Verdict
**VERIFIED**

CI zu PR 258 fuer HEAD 5cbaa77 gruen (gitleaks, test: volle Suite mit Chromium und WebKit). Lokal ohne Browser 2498 passed, eigene Stichprobe 644 passed. holen()-Umstellung korrekt, Fehler und 401 in laufendesWort geschluckt, #239-Code erhalten, src additiv. Hinweis: origin/main ist um #246 (zuordnung.py) weiter, sauberer Merge.
Code reference: src/belege/dienst.py:1843
Code reference: src/belege/texte_de.py:12
Code reference: src/belege/versionswort.py:28
Code reference: src/belege/web/app.js:1740
Code reference: src/belege/web/sw.js:53

## Geprüfte Dateien

- sha256:b86ea40fc204668a012c84ba6b422c1df400829f45da8cb226988b4f5ce2d40d  src/belege/dienst.py
- sha256:4bdb2a817c97230732922503b7e15448372d09e3adfe531f298d026d5fdaa6be  src/belege/texte_de.py
- sha256:d2652ab6dc599c41425890eae19e30749b6adff9c0c011297103e851a75e0f1f  src/belege/versionswort.py
- sha256:c798604fdeb64144638100c51c000b7c6acace15272f73ca4cfb44e088331f09  src/belege/web/app.js
- sha256:d90fc166753c31f26a1cdc7933b6e0b5302b7e3ad51167e9f039736f0f3c8063  src/belege/web/sw.js

## Prüfbasis

- base: a19df60b5cf26c2d04c5aca84e6c80c69c47ef54
- blob:828ac071eaaf24c07e815099f15e22c03cec87e0  src/belege/dienst.py
- blob:3a57f043f4785be2c58d78e18b901d4895d118e4  src/belege/texte_de.py
- blob:b76bd5f5284d1e7517574a8f53b2744888083f94  src/belege/versionswort.py
- blob:280abbb4bd8b1621ee60a85b0b04764e6ebcdfa5  src/belege/web/app.js
- blob:abf192f3d8ea5f185b1307ab66a8bea4d73c6f5e  src/belege/web/sw.js
- fp:4f239c79b785c947cc73cabe6686ff9a2e04289930f2077f85b48e9ff80c7854  src/belege/dienst.py
- fp:6bced62151373a3dc1ec0d9492e9dbe52a85c8bcf1682b9ae44b84cb68ef5797  src/belege/texte_de.py
- fp:31c849ee6bb05377f7cfabd1d9a70c63f6097e015ed2c4f4f4c068ee10e3619d  src/belege/versionswort.py
- fp:c00036fb56fb7c27bc144d4753258107e6b16c9bd7da72525969d31ffda0fb9b  src/belege/web/app.js
- fp:265906438d20118faee9bb2dc12b97403b76ed331ed7c3225f3056dffc5265d4  src/belege/web/sw.js
