# Adversary Dialog — geraete-fehler-melden
Spec: docs/specs/fast/geraete-fehler-melden.md
Datum: 2026-12-27 22:24

## Checkliste
- [ ] **AC-1:** Given ein angemeldeter Browser (Chromium und WebKit) / When in der App ein nicht abgefangener Fehler und ein nicht abgefangener Promise-Fehler auftreten und danach eine Liste erfolgreich lädt / Then liegen beim Dienst je eine Zeile `fehler` (mit `app.js:<Zeile>` oder `spur.js:<Zeile>`, ohne vollen Pfad) und `ablehnung` mit der gekürzten Meldung, dazu eine Zeile `start`.
- [ ] **AC-2:** Given eine Anfrage an `/api/aufgaben`, deren Antwort der Test 6 s zurückhält / When die Seite dabei sichtbar ist / Then liegt beim Dienst nach dem nächsten Senden eine Zeile `haengt` mit Pfad `/api/aufgaben` und Dauer ≥ 5000 ms; eine Anfrage, die an der Zeitgrenze abbricht, steht als `anfrage` mit Ergebnis `zeitgrenze`.
- [ ] **AC-3:** Given eine Suche mit einem erfundenen Suchbegriff und Abrufe von Pfaden mit Beleg- und Zahlungskennungen / When die Zeilen beim Dienst ankommen / Then enthält keine gespeicherte Zeile den Suchbegriff, eine Kennung, eine Abfrage (`?`) oder eine E-Mail-Adresse; die Pfade stehen als `/api/zahlungen/{x}/suche` bzw. `/api/aufgaben/{x}/datei`. `spurPfad` und `spurText` erfüllen das auch für jede Route aus `dienst.app_bauen` (Test über die Routenliste).
- [ ] **AC-4:** Given der Dienst / When `POST /api/geraetelog` ohne Sitzung, mit fremder Herkunft oder mit einem Körper außerhalb der Grenzen (unbekannte Art, verschachtelte Angaben, zu langer Text, mehr als 500 Zeilen, falsches Gerät) kommt / Then antwortet er 401, 403 bzw. 400 und speichert nichts; mit Sitzung und gültigem Körper 200, dieselbe Zeile zweimal gesendet steht einmal da, und Zeilen älter als 60 Tage sind nach dem nächsten Speichern weg.
- [ ] **AC-5:** Given ein Browser, in dem `localStorage` jeden Zugriff verweigert, oder ein Dienst, der `/api/geraetelog` mit 500 beantwortet / When die App startet und Listen lädt / Then zeigt sie die Aufgaben wie sonst, ohne Fehlermeldung; Zeilen, deren Senden scheiterte (Netz, 401, 500), gehen beim nächsten gelungenen Senden mit hinauf, ein mit 400 abgewiesenes Paket hält spätere nicht auf.
- [ ] **AC-6:** Given mehr als 3000 Zeilen oder Zeilen älter als 7 Tage im Gerätespeicher / When die Spur geladen oder fortgeschrieben wird / Then bleiben nur die neuesten 3000 Zeilen der letzten 7 Tage, und die Nummer neuer Zeilen liegt über der zuletzt gesendeten.

## Dialog

### Runde 1
**Adversary:** F001 nachstellen: Zahlen >= 2^63, bool, NaN, Infinity, 1e999, 1.0, Zahlen mit 5000 Stellen, -2^63-1 in d, 100000 Klammern, ungueltiges UTF-8, doppelte Schluessel.
**Implementierer/Beleg (Testclient-Lauf, eigener Wegwerf-Test, danach geloescht):** 2^63 in s: 400; -2^63-1 in d: 400; NaN/Infinity/1e999/1.0/true als s: 400; 5000-stellige Zahl: 400; Klammerbombe: 400; Bytes 0xFF: 400; 2^63-1 in s, t und -2^63 in d: 200 und gespeichert. Grenze greift. Tests test_geraetelog.py und test_spur.py: 80 passed (Chromium+WebKit).
Code reference: src/belege/geraetelog.py:21
**Adversary:** Andere Wege zu 500 suchen: Unicode-Surrogat, unhashbare Art.
**Befund:** Koerper mit "meldung":"\ud800" (allein stehendes Surrogat) -> 500 (UnicodeEncodeError in sqlite beim INSERT, nichts gespeichert). Koerper mit "k":["x"] oder "k":{"a":1} -> 500 (TypeError unhashable bei `z["k"] not in ARTEN`). Das Surrogat kommt aus der App selbst: spurText kuerzt per String.slice(0,200) mitten durch ein Emoji; JSON.stringify schreibt dann "\ud83d". Nachstellung node: spurText("z".repeat(199)+"😀x") -> Laenge 200, JSON endet auf "\ud83d". Der Server antwortet 500, das Geraet haelt das Paket (500 = spaeter erneut) und alle spaeteren Zeilen auf: genau der Fall, den die Klarstellung zu F001 verhindern will.
Code reference: src/belege/geraetelog.py:36
Code reference: src/belege/web/spur.js:68

### Runde 2
**Adversary:** F002 nachstellen mit node (spur.js importiert, 38 Eingaben).
**Beleg bestanden:** "Rechnung_Beispiel_GmbH.pdf fehlt" -> "{datei} fehlt"; "/belege/Beispiel.pdf" -> "{datei}"; ".PDF", ".tar.gz", ".jpeg", ".xlsx" -> {datei}; "at app.js:12" bleibt; "x-app.js" -> {datei}; "evil/app.js" bleibt (Ausnahme gilt nach Pfad, harmlos).
**Befund F003 (Dateiname bleibt stehen):** "Beispiel_Rechnung.pdf." (Satzpunkt am Ende) -> unveraendert, weil das Lookahead (?![\w.-]) den Punkt nicht zulaesst. Spec: jedes Wort mit Dateiendung -> {datei}. Ebenso "Rechnung_ä.pdf" und "ä.pdf" unveraendert, "Müller_Rechnung.pdf" -> "Mü{datei}" (Namensanfang bleibt), weil \w in JS ohne Flag u kein ä erfasst; deutsche Dateinamen mit Umlauten sind der Normalfall. "Rechnung(1).pdf" unveraendert.
**Befund F004 (Nebenwirkung, niedrig):** "v1.23" -> {datei}; "https://example.org/a/b.html" -> "https:{datei}". Folgenlos fuer den Datenschutz.
Code reference: src/belege/web/spur.js:76
**Adversary:** AC-3 Routenliste: jede Route aus app_bauen (aus der Ausgabe von add_get/add_post gelesen, inkl. neuer Firmenpostfach-Routen) gegen WORTE.
**Beleg:** alle festen Stuecke (api, aufgaben, zahlungen, finom, rueckruf, belege, geraetelog, version, ...) stehen in WORTE; Platzhalter/Kennungen werden {x}. test_spur laeuft gruen (Routenlistentest). Hinweis: die Pruefung gegen die Liste ist im Test; eigene Stichprobe hat keine Luecke gefunden.
Code reference: src/belege/dienst.py:1921
**Adversary:** AC-1, AC-2, AC-5, AC-6, Nicht-Aendern: App-Verhalten, sw.js, app.js.
**Beleg:** Browsertests in test_spur.py (Chromium+WebKit) gruen; spurStarten steht in app.js als Zeile 6 vor dem Laden der Texte; die eigene Sendeanfrage wird nicht mitgeschrieben; sw.js fuehrt /app/spur.js; Annahme hinter Anmeldung (kein @frei auf geraetelog_annehmen).
Code reference: src/belege/web/app.js:6
Code reference: src/belege/web/sw.js:17
Code reference: src/belege/dienst.py:1833

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**BROKEN**

F001-Grenze 2^63-1 haelt. Aber: allein stehendes Surrogat und unhashbares k fuehren weiter zu 500 (HIGH, aus der App erreichbar); Dateinamen mit Satzpunkt/Umlaut bleiben in spurText stehen (MEDIUM).

## Geprüfte Dateien

- sha256:8babf968f1359b5e97901ae63d96972a44496a98ab090865d98917bad282c7f0  src/belege/dienst.py
- sha256:ad15671338dd2368a472348c5846e7fb08c94ed2b9733b519be7d8a2ea57c129  src/belege/geraetelog.py
- sha256:1a2277de7b8ad2e8d7d998e79a37123e8ced4aab6640cc783d76a7d8d08eaa17  src/belege/web/app.js
- sha256:d7f11678f3fb46bacc267a7a5464c3b3ab9cbfa37b3e239c58f42d2b44ce6596  src/belege/web/spur.js
- sha256:6f30b74f69c569661fe26de57962564ac67815ea6d14045109a80ebedd56da79  src/belege/web/sw.js

## Prüfbasis

- base: 191d4fb20e0d1231b62db1754a4ad8b1108801df
- blob:7c706eabc45d62c490e6bcd97c24c75a3040a998  src/belege/dienst.py
- blob:2dfd297f3557c37232d6f6885d7ad09f47282bbd  src/belege/geraetelog.py
- blob:be0423689f8f12b08ba98c3826804633841a2890  src/belege/web/app.js
- blob:f05acbeb2f1923423a9bfa578860fbc28bd0b010  src/belege/web/spur.js
- blob:7ac91989acdbc77173676ac22a524ac06ac83f88  src/belege/web/sw.js
- fp:11dd4ab0b528df12d057c516b1d0d9e37ce6d2b5da9b8b16eb9421a239721e48  src/belege/dienst.py
- fp:42fc884917757ed0f210ced15682ec1376fab8fb9a8eba6f6f930575b3352d1d  src/belege/geraetelog.py
- fp:08ff09a6f7718de439012d6a9a78442799913d26dbde8a35398cc841aed55657  src/belege/web/app.js
- fp:50884c5a3ad731cfa12e9a4fa17d41b19f620510de2219d79e1d0a2cd51005c8  src/belege/web/spur.js
- fp:efffacf9d7951db31c059307f8c3679860d9add799c15cd72ddb0c6d083717a9  src/belege/web/sw.js
