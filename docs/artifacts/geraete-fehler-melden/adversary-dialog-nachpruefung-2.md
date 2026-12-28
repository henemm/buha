# Adversary Dialog — geraete-fehler-melden
Spec: docs/specs/fast/geraete-fehler-melden.md
Datum: 2026-12-27 22:31

## Checkliste
- [ ] **AC-1:** Given ein angemeldeter Browser (Chromium und WebKit) / When in der App ein nicht abgefangener Fehler und ein nicht abgefangener Promise-Fehler auftreten und danach eine Liste erfolgreich lädt / Then liegen beim Dienst je eine Zeile `fehler` (mit `app.js:<Zeile>` oder `spur.js:<Zeile>`, ohne vollen Pfad) und `ablehnung` mit der gekürzten Meldung, dazu eine Zeile `start`.
- [ ] **AC-2:** Given eine Anfrage an `/api/aufgaben`, deren Antwort der Test 6 s zurückhält / When die Seite dabei sichtbar ist / Then liegt beim Dienst nach dem nächsten Senden eine Zeile `haengt` mit Pfad `/api/aufgaben` und Dauer ≥ 5000 ms; eine Anfrage, die an der Zeitgrenze abbricht, steht als `anfrage` mit Ergebnis `zeitgrenze`.
- [ ] **AC-3:** Given eine Suche mit einem erfundenen Suchbegriff und Abrufe von Pfaden mit Beleg- und Zahlungskennungen / When die Zeilen beim Dienst ankommen / Then enthält keine gespeicherte Zeile den Suchbegriff, eine Kennung, eine Abfrage (`?`) oder eine E-Mail-Adresse; die Pfade stehen als `/api/zahlungen/{x}/suche` bzw. `/api/aufgaben/{x}/datei`. `spurPfad` und `spurText` erfüllen das auch für jede Route aus `dienst.app_bauen` (Test über die Routenliste).
- [ ] **AC-4:** Given der Dienst / When `POST /api/geraetelog` ohne Sitzung, mit fremder Herkunft oder mit einem Körper außerhalb der Grenzen (unbekannte Art, verschachtelte Angaben, zu langer Text, mehr als 500 Zeilen, falsches Gerät) kommt / Then antwortet er 401, 403 bzw. 400 und speichert nichts; mit Sitzung und gültigem Körper 200, dieselbe Zeile zweimal gesendet steht einmal da, und Zeilen älter als 60 Tage sind nach dem nächsten Speichern weg.
- [ ] **AC-5:** Given ein Browser, in dem `localStorage` jeden Zugriff verweigert, oder ein Dienst, der `/api/geraetelog` mit 500 beantwortet / When die App startet und Listen lädt / Then zeigt sie die Aufgaben wie sonst, ohne Fehlermeldung; Zeilen, deren Senden scheiterte (Netz, 401, 500), gehen beim nächsten gelungenen Senden mit hinauf, ein mit 400 abgewiesenes Paket hält spätere nicht auf.
- [ ] **AC-6:** Given mehr als 3000 Zeilen oder Zeilen älter als 7 Tage im Gerätespeicher / When die Spur geladen oder fortgeschrieben wird / Then bleiben nur die neuesten 3000 Zeilen der letzten 7 Tage, und die Nummer neuer Zeilen liegt über der zuletzt gesendeten.

## Dialog

### Runde 1
**Adversary:** F-A nachgestellt: 24 Rohkörper per echtem Dienst (aiohttp-Client, angemeldet) gegen POST /api/geraetelog: Surrogat in meldung/Feldname/geraet, k als Liste/Objekt/Zahl/null, 100000-fach verschachtelt, 5000-stellige Ganzzahl, 1e999, NaN, Ungültiges UTF-8, BOM, leerer Körper, doppelte Schlüssel, unhashbare Werte. Ergebnis: überall 400 und 0 gespeicherte Zeilen; nur NUL-Zeichen im Text und t=2^63-1 gelten (200, speicherbar). Kein 500. spurText("z"*199+"😀x") in Chromium und WebKit: 200 Zeichen, kein allein stehendes Surrogat; auch bei Surrogaten an Position 199/1000 und spurPfad mit Surrogat.
**Implementierer:** Code reference: src/belege/geraetelog.py:36 (_text per UTF-8), :48 (k nur str in ARTEN), src/belege/web/spur.js:63 (heil vor und nach Kürzen).
**Adversary:** F-B: Beispiel_Rechnung.pdf., Rechnung_ä.pdf, ä.pdf, Müller_Rechnung.pdf, Rechnung(1).pdf, 日本語.pdf → {datei}; app.js, spur.js:, sw.js, viewport.js bleiben; /pfad/app.js:5 bleibt. In Chromium und WebKit gleich. Angriff: Dateinamen in zerlegter Form (NFD, wie macOS/iOS sie ablegen): "Mu\u0308ller_Rechnung.pdf" wird "Mü{datei}" (Namensanfang bleibt), "a\u0308.pdf" bleibt unverändert, in beiden Browsern. Klasse [\p{L}\p{N}_.()-] enthält keine \p{M}. Spec (Klarstellung 2): "alle Buchstaben und Ziffern (Unicode, also auch Umlaute)" – ein zerlegtes ä ist ein Umlaut. Außerdem Emoji im Namen ("Beleg_😀.pdf") unverändert (nicht in der Spec-Klasse, nur LOW).
**Implementierer:** keine Gegenbeweise; Code reference: src/belege/web/spur.js:68.
**Adversary:** Frühere Befunde: 2^63-Grenze und F002 (Dateinamen) – 90 Tests in tests/test_geraetelog.py und tests/test_spur.py grün (90 passed, Chromium und WebKit); AC-3-Routenprüfung grün; Grenzfall t=2^63-1 → 200, s=10^5000 → 400.
Code reference: src/belege/dienst.py:1833
Code reference: src/belege/web/app.js:1
Code reference: src/belege/web/sw.js:17

### Runde 2
**Adversary:** Belegzeilen je geänderte Datei (F003 liegt in spur.js).
Code reference: src/belege/geraetelog.py:36
Code reference: src/belege/web/spur.js:68

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**BROKEN**

F-A behoben, F001 und F002 nicht zurück, aber F003 (MEDIUM, spur.js:68): zerlegte (NFD) Umlaute in Dateinamen lassen Namensteile stehen. Nachstellung: spurText("Mu\u0308ller_Rechnung.pdf") ergibt "Mü{datei}", spurText("a\u0308.pdf") bleibt unverändert (Chromium und WebKit). Abhilfe: \p{M} in die Klasse oder vorher normalize('NFC'). F004 (LOW): Emoji im Namen ("Beleg_😀.pdf") bleibt; Spec-Klarstellung nötig, ob \p{Extended_Pictographic}/Emoji zählen.

## Geprüfte Dateien

- sha256:8babf968f1359b5e97901ae63d96972a44496a98ab090865d98917bad282c7f0  src/belege/dienst.py
- sha256:1a2277de7b8ad2e8d7d998e79a37123e8ced4aab6640cc783d76a7d8d08eaa17  src/belege/web/app.js
- sha256:6f30b74f69c569661fe26de57962564ac67815ea6d14045109a80ebedd56da79  src/belege/web/sw.js

## Prüfbasis

- base: 4dd85703f72770b2d79d5925885dd3c5965b285d
- blob:7c706eabc45d62c490e6bcd97c24c75a3040a998  src/belege/dienst.py
- blob:be0423689f8f12b08ba98c3826804633841a2890  src/belege/web/app.js
- blob:7ac91989acdbc77173676ac22a524ac06ac83f88  src/belege/web/sw.js
- fp:11dd4ab0b528df12d057c516b1d0d9e37ce6d2b5da9b8b16eb9421a239721e48  src/belege/dienst.py
- fp:08ff09a6f7718de439012d6a9a78442799913d26dbde8a35398cc841aed55657  src/belege/web/app.js
- fp:efffacf9d7951db31c059307f8c3679860d9add799c15cd72ddb0c6d083717a9  src/belege/web/sw.js

## Verdict
**BROKEN**

Bestätigt: F003 (MEDIUM) NFD-Umlaute in Dateinamen, spur.js:68.

## Geprüfte Dateien

- sha256:8babf968f1359b5e97901ae63d96972a44496a98ab090865d98917bad282c7f0  src/belege/dienst.py
- sha256:b10324beed413404af843c06fc1dd68ce5f36bf56e1aa1ee8d3d6f80c39e38b0  src/belege/geraetelog.py
- sha256:1a2277de7b8ad2e8d7d998e79a37123e8ced4aab6640cc783d76a7d8d08eaa17  src/belege/web/app.js
- sha256:f5d8f606bc57f8f80d4696da2cad82cf6cee573f60eb8982a6994087f72bb058  src/belege/web/spur.js
- sha256:6f30b74f69c569661fe26de57962564ac67815ea6d14045109a80ebedd56da79  src/belege/web/sw.js

## Prüfbasis

- base: 4dd85703f72770b2d79d5925885dd3c5965b285d
- blob:7c706eabc45d62c490e6bcd97c24c75a3040a998  src/belege/dienst.py
- blob:d29f51323203b2af3abfbbb09cf750087f81b354  src/belege/geraetelog.py
- blob:be0423689f8f12b08ba98c3826804633841a2890  src/belege/web/app.js
- blob:f675136372b8354da4f8c70e873d43a3e5226438  src/belege/web/spur.js
- blob:7ac91989acdbc77173676ac22a524ac06ac83f88  src/belege/web/sw.js
- fp:11dd4ab0b528df12d057c516b1d0d9e37ce6d2b5da9b8b16eb9421a239721e48  src/belege/dienst.py
- fp:147f242d65c7f9c42931ffbd59f1c438826d40fffb2cf00858c87ffa9f7e3566  src/belege/geraetelog.py
- fp:08ff09a6f7718de439012d6a9a78442799913d26dbde8a35398cc841aed55657  src/belege/web/app.js
- fp:ef411fb8e45a5320850cc42471b86fcbb9dd352dfe138987168a9080da80fbaa  src/belege/web/spur.js
- fp:efffacf9d7951db31c059307f8c3679860d9add799c15cd72ddb0c6d083717a9  src/belege/web/sw.js
