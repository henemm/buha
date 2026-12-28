# Adversary Dialog — geraete-fehler-melden
Spec: docs/specs/fast/geraete-fehler-melden.md
Datum: 2026-12-28 07:20

## Checkliste
- [x] **AC-1:** Given ein angemeldeter Browser (Chromium und WebKit) / When in der App ein nicht abgefangener Fehler und ein nicht abgefangener Promise-Fehler auftreten und danach eine Liste erfolgreich lädt / Then liegen beim Dienst je eine Zeile `fehler` (mit `app.js:<Zeile>` oder `spur.js:<Zeile>`, ohne vollen Pfad) und `ablehnung` mit der gekürzten Meldung, dazu eine Zeile `start`. — Beleg: 92 passed
- [x] **AC-2:** Given eine Anfrage an `/api/aufgaben`, deren Antwort der Test 6 s zurückhält / When die Seite dabei sichtbar ist / Then liegt beim Dienst nach dem nächsten Senden eine Zeile `haengt` mit Pfad `/api/aufgaben` und Dauer ≥ 5000 ms; eine Anfrage, die an der Zeitgrenze abbricht, steht als `anfrage` mit Ergebnis `zeitgrenze`. — Beleg: 92 passed
- [x] **AC-3:** Given eine Suche mit einem erfundenen Suchbegriff und Abrufe von Pfaden mit Beleg- und Zahlungskennungen / When die Zeilen beim Dienst ankommen / Then enthält keine gespeicherte Zeile den Suchbegriff, eine Kennung, eine Abfrage (`?`) oder eine E-Mail-Adresse; die Pfade stehen als `/api/zahlungen/{x}/suche` bzw. `/api/aufgaben/{x}/datei`. `spurPfad` und `spurText` erfüllen das auch für jede Route aus `dienst.app_bauen` (Test über die Routenliste). — Beleg: 92 passed
- [x] **AC-4:** Given der Dienst / When `POST /api/geraetelog` ohne Sitzung, mit fremder Herkunft oder mit einem Körper außerhalb der Grenzen (unbekannte Art, verschachtelte Angaben, zu langer Text, mehr als 500 Zeilen, falsches Gerät) kommt / Then antwortet er 401, 403 bzw. 400 und speichert nichts; mit Sitzung und gültigem Körper 200, dieselbe Zeile zweimal gesendet steht einmal da, und Zeilen älter als 60 Tage sind nach dem nächsten Speichern weg. — Beleg: 92 passed
- [x] **AC-5:** Given ein Browser, in dem `localStorage` jeden Zugriff verweigert, oder ein Dienst, der `/api/geraetelog` mit 500 beantwortet / When die App startet und Listen lädt / Then zeigt sie die Aufgaben wie sonst, ohne Fehlermeldung; Zeilen, deren Senden scheiterte (Netz, 401, 500), gehen beim nächsten gelungenen Senden mit hinauf, ein mit 400 abgewiesenes Paket hält spätere nicht auf. — Beleg: 92 passed
- [x] **AC-6:** Given mehr als 3000 Zeilen oder Zeilen älter als 7 Tage im Gerätespeicher / When die Spur geladen oder fortgeschrieben wird / Then bleiben nur die neuesten 3000 Zeilen der letzten 7 Tage, und die Nummer neuer Zeilen liegt über der zuletzt gesendeten. — Beleg: 92 passed

## Dialog

### Runde 1
**Adversary:** F003/F004 nachstellen, in Chromium und WebKit (Wegwerf-Probe, eigener Browserlauf je Art): spurText("Mu\u0308ller_Rechnung.pdf"), "a\u0308.pdf", "Beleg_😀.pdf", "Fehler in /Users/x/Beleg_😀.pdf.", "日本語.pdf, ok", 100 Emoji vor .pdf, 199 x + Emoji (Kürzung).
**Implementierer:** Beide Browser liefern identisch "{datei}", "{datei}", "{datei}", "Fehler in {datei}.", "{datei}, ok", "{datei}"; 199x+Emoji wird auf 199 Zeichen gekürzt, Emoji-Hälfte entfernt (kein Surrogat). Eigene Skripte bleiben: "Error app.js:12 tastatur.js:3 installieren.js:4" und "x/installieren.js:4" unverändert, "foo.js:3" -> "{datei}:3". Ausnahmeliste EIGENE = app, spur, sw, tastatur, installieren, viewport = alle 6 Skripte unter web/ (ls geprüft); Test test_286_eigene_skripte... gleicht per glob ab.
Code reference: src/belege/web/spur.js:79
**Adversary:** Regel-Ränder: Satzzeichen, Trenner, Laufzeit, Regex-Angriffe.
**Implementierer:** "a.pdf." -> "{datei}."; "(Beleg.pdf)" -> "{datei})"; 'Beleg.pdf' in Anführungszeichen bleibt umschlossen; "Beleg.pdf;rm" -> "{datei};rm"; "file.tar.gz" -> "{datei}"; "x.pdf?token=abc" -> "{datei}"; "a@b.de und c.pdf" -> "{adresse} und {datei}"; "my file name.pdf" -> "my file {datei}" (nur letztes Wort, laut Klarstellung gewollt). Laufzeit 1000 Zeichen mit "a."x500, "a/"x500, "."x1000, "/."x500: 17 ms gesamt, kein Backtracking-Problem. Ränder, die zurückbleiben, aber spec-konform sind (LOW, Hinweis): "Rechnung.pdf_v2"/"a.pdf-1" (Endung dort 6 Zeichen, Lookahead schützt gegen Teil-Treffer), "Beleg.numbers" (Endung >4), "Beleg.p\u0308df" (Kombinationszeichen in der Endung, keine Buchstabe/Ziffer), "C:\Users\max\Rechnung.pdf" -> "C:\Users\max\{datei}" (Backslash ist laut Klarstellung Trenner, Verzeichnis bleibt). Keine Verletzung des Wortlauts, daher nur Hinweis.
Code reference: src/belege/web/spur.js:80

### Runde 2
**Adversary:** Frühere Befunde: F001 (2^63), F-A (nie 500), F-B, F002; Server-Seite und App-Verdrahtung nach Rebase auf Kontomenü #322.
**Implementierer:** pruefen: s=2^63-1 True, 2^63 False, t=2^63 False, d-Zahl 2^63 False, -2^63 True, -2^63-1 False; k Liste/None False; lone Surrogat in d und in geraet False; s=True/1.0 False, t=-1 False, nan/inf False, Körper None/[]/"x"/[[]]/[None] False, d=None False. Route /api/geraetelog hinter Anmeldung (kein @frei), 400 {"fehler":"geraetelog"} bei pruefen False. Rebase: merge-base = Hauptstand 2436f5d (Kontomenü #322 enthalten); test_286_ac3_spurpfad_und_spurtext_fuer_jede_route läuft über app.router.routes() (>40 Routen) und ist grün; AC-1 fehler mit app.js:<Zeile> grün in beiden Browsern. app.js sendet über anfrage(...,mitschreiben=false), sw.js führt /app/spur.js. Gezielte Tests: 92 passed (test_geraetelog.py, test_spur.py), Chromium und WebKit je ein Start.
Code reference: src/belege/geraetelog.py:1
Code reference: src/belege/dienst.py:1987
Code reference: src/belege/web/app.js:20
Code reference: src/belege/web/sw.js:17

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle AC belegt, F003/F004 behoben (NFC + Trenner-Regel in beiden Browsern), frühere Befunde nicht zurückgekehrt, 92 gezielte Tests grün. Nur LOW-Hinweise zu Rändern, die dem Wortlaut der Klarstellung entsprechen.

## Geprüfte Dateien

- sha256:24db2a950fbe7130ff388d6787705eb2303eb4af208f9df7ee5f9be3181b1d8f  src/belege/dienst.py
- sha256:b10324beed413404af843c06fc1dd68ce5f36bf56e1aa1ee8d3d6f80c39e38b0  src/belege/geraetelog.py
- sha256:f75849d1bce49cd1b6c8329415fd4da0f7cffb57cd423df4d3979dae1d41953b  src/belege/web/app.js
- sha256:75abaec742e9eb90631b463b51f60005138dcd555856340fc8364c980da3b260  src/belege/web/spur.js
- sha256:2953388c4b65956a5f3d7d407e484ae3fe92f1f0132842c0853bb89296e0f8a1  src/belege/web/sw.js

## Prüfbasis

- base: 2436f5d6c3aa04dd4e81b70cdd4b0548d37ad204
- blob:619ec95e61d187456562998b6c8bc676858e966a  src/belege/dienst.py
- blob:d29f51323203b2af3abfbbb09cf750087f81b354  src/belege/geraetelog.py
- blob:80739ccb2657bd7b01f16a86cdca8cbce737b2b5  src/belege/web/app.js
- blob:0cf35a82991ad7e0c255b316a9b7ee22c58d3ba1  src/belege/web/spur.js
- blob:2b633cc992392eca3d6e3da6e48eae77930ee4dc  src/belege/web/sw.js
- fp:5a0b286131cd66f5d7ba06fb9e546445bd5d69a79a196f2b0397ed7d238b2b92  src/belege/dienst.py
- fp:147f242d65c7f9c42931ffbd59f1c438826d40fffb2cf00858c87ffa9f7e3566  src/belege/geraetelog.py
- fp:08ff09a6f7718de439012d6a9a78442799913d26dbde8a35398cc841aed55657  src/belege/web/app.js
- fp:602a57fe01494143f49ab9964428fb340091d3680904e4e3b61bf2c6b0f777d0  src/belege/web/spur.js
- fp:dae9e9f9a478699299d9a625bf2b58bdddaaf23ca46a8fa600b0ee3caf973f40  src/belege/web/sw.js
