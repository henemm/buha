# Adversary Dialog — geraete-fehler-melden
Spec: docs/specs/fast/geraete-fehler-melden.md
Datum: 2026-12-28 10:04

## Checkliste
- [x] **AC-1:** Given ein angemeldeter Browser (Chromium und WebKit) / When in der App ein nicht abgefangener Fehler und ein nicht abgefangener Promise-Fehler auftreten und danach eine Liste erfolgreich lädt / Then liegen beim Dienst je eine Zeile `fehler` (mit `app.js:<Zeile>` oder `spur.js:<Zeile>`, ohne vollen Pfad) und `ablehnung` mit der gekürzten Meldung, dazu eine Zeile `start`. — Beleg: 809 passed in 94.87s
- [x] **AC-2:** Given eine Anfrage an `/api/aufgaben`, deren Antwort der Test 6 s zurückhält / When die Seite dabei sichtbar ist / Then liegt beim Dienst nach dem nächsten Senden eine Zeile `haengt` mit Pfad `/api/aufgaben` und Dauer ≥ 5000 ms; eine Anfrage, die an der Zeitgrenze abbricht, steht als `anfrage` mit Ergebnis `zeitgrenze`. — Beleg: 809 passed in 94.87s
- [x] **AC-3:** Given eine Suche mit einem erfundenen Suchbegriff und Abrufe von Pfaden mit Beleg- und Zahlungskennungen / When die Zeilen beim Dienst ankommen / Then enthält keine gespeicherte Zeile den Suchbegriff, eine Kennung, eine Abfrage (`?`) oder eine E-Mail-Adresse; die Pfade stehen als `/api/zahlungen/{x}/suche` bzw. `/api/aufgaben/{x}/datei`. `spurPfad` und `spurText` erfüllen das auch für jede Route aus `dienst.app_bauen` (Test über die Routenliste). — Beleg: 809 passed in 94.87s
- [x] **AC-4:** Given der Dienst / When `POST /api/geraetelog` ohne Sitzung, mit fremder Herkunft oder mit einem Körper außerhalb der Grenzen (unbekannte Art, verschachtelte Angaben, zu langer Text, mehr als 500 Zeilen, falsches Gerät) kommt / Then antwortet er 401, 403 bzw. 400 und speichert nichts; mit Sitzung und gültigem Körper 200, dieselbe Zeile zweimal gesendet steht einmal da, und Zeilen älter als 60 Tage sind nach dem nächsten Speichern weg. — Beleg: 809 passed in 94.87s
- [x] **AC-5:** Given ein Browser, in dem `localStorage` jeden Zugriff verweigert, oder ein Dienst, der `/api/geraetelog` mit 500 beantwortet / When die App startet und Listen lädt / Then zeigt sie die Aufgaben wie sonst, ohne Fehlermeldung; Zeilen, deren Senden scheiterte (Netz, 401, 500), gehen beim nächsten gelungenen Senden mit hinauf, ein mit 400 abgewiesenes Paket hält spätere nicht auf. — Beleg: 809 passed in 94.87s
- [x] **AC-6:** Given mehr als 3000 Zeilen oder Zeilen älter als 7 Tage im Gerätespeicher / When die Spur geladen oder fortgeschrieben wird / Then bleiben nur die neuesten 3000 Zeilen der letzten 7 Tage, und die Nummer neuer Zeilen liegt über der zuletzt gesendeten. — Beleg: 809 passed in 94.87s

## Dialog

### Runde 1
**Adversary:** Beweis fuer AC-1 bis AC-6 nach neuem Hauptstand: Browser- und Dienst-Tests muessen gruen sein, nicht nur Texte.
**Implementierer:** Gezielter Lauf tests/test_geraetelog.py, test_spur.py, test_dienst.py, test_anmeldeseite.py: 809 passed in 94.87s (Chromium und WebKit je gestartet). Deckt AC-1 (fehler/ablehnung/start), AC-2 (haengt, zeitgrenze), AC-3 (Pfade, Datenbankinhalt), AC-4 (401/403/400/200, Doppelsendung, 60 Tage), AC-5 (localStorage gesperrt, 500, 400), AC-6 (Kuerzung, Nummer).
Code reference: src/belege/geraetelog.py:30
Code reference: src/belege/dienst.py:1987

### Runde 2
**Adversary:** Notiz 9 wortlaut, Stand, eigene Dateien; dazu Grenzfaelle von pruefen.
**Implementierer:** texte_de.py Zeilen 74-75: notiz.9.satz = "BuHa merkt sich jetzt Fehler und Haenger auf deinem Geraet und meldet sie, damit sie behoben werden koennen." und notiz.9.punkt.1 = "Dabei gehen keine Belegdaten mit: keine Absender, Betraege, Dateinamen oder Suchbegriffe." (wortgleich zur Klarstellung vom 28.12.2026, mit Umlauten). Notiz 8 (#316, Zeilen 72-73) unveraendert; der Diff gegen origin/main fuegt nur diese zwei Texte ein. tests/notizen_stand.json endet mit "bacb38e826b6ed5d": 9; dienst.STAND_DER_APP ist selbst bacb38e826b6ed5d (live gerechnet). EIGENE in spur.js:60 listet app, spur, sw, tastatur, installieren, viewport = alle sechs Skripte unter web/; test_spur.py:248 vergleicht mit glob. Probe pruefen: s=True, t=2^63, k als Liste, Float, Surrogat, leere Zeilen, None werden abgewiesen; s=2^63-1 und Bool in d angenommen. app.js: spurStarten zuerst (Zeile 8), Sendeanfrage mit mitschreiben=false, sw.js enthaelt /app/spur.js. Kein neuer sichtbarer Text ausser Notiz 9.
Code reference: src/belege/texte_de.py:74
Code reference: tests/notizen_stand.json:10
Code reference: src/belege/web/spur.js:60
Code reference: src/belege/web/app.js:8
Code reference: src/belege/web/sw.js:17

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

809 gezielte Tests gruen, Notiz 9 und Stand wortgleich, keine Brueche gefunden.

## Geprüfte Dateien

- sha256:24db2a950fbe7130ff388d6787705eb2303eb4af208f9df7ee5f9be3181b1d8f  src/belege/dienst.py
- sha256:b10324beed413404af843c06fc1dd68ce5f36bf56e1aa1ee8d3d6f80c39e38b0  src/belege/geraetelog.py
- sha256:099b5c1c9594817ecfe6ea1765b5f9e8afd749b48bfd69dde918fa9c26295b0c  src/belege/texte_de.py
- sha256:28a90daed84016b2b92d1f1f6db212cb44cd527984df114b7625d9710bcc8276  src/belege/web/app.js
- sha256:75abaec742e9eb90631b463b51f60005138dcd555856340fc8364c980da3b260  src/belege/web/spur.js
- sha256:2953388c4b65956a5f3d7d407e484ae3fe92f1f0132842c0853bb89296e0f8a1  src/belege/web/sw.js
- sha256:8449ab3b4ad7606b79f57c003db3f50e0431e19f379b373c9cf09b7cb18a2d8a  tests/notizen_stand.json

## Prüfbasis

- base: 5c4685a66bc93e439e92ccd74d923a55f4395c69
- blob:619ec95e61d187456562998b6c8bc676858e966a  src/belege/dienst.py
- blob:d29f51323203b2af3abfbbb09cf750087f81b354  src/belege/geraetelog.py
- blob:17f453f8fbaf2985f213cb6612aced8d9a84c79c  src/belege/texte_de.py
- blob:2524919d76a08833aaaddf0a8960968c1af5e2f6  src/belege/web/app.js
- blob:0cf35a82991ad7e0c255b316a9b7ee22c58d3ba1  src/belege/web/spur.js
- blob:2b633cc992392eca3d6e3da6e48eae77930ee4dc  src/belege/web/sw.js
- blob:a4999cfa2a83ff97e1982366e6691fb75d5024d2  tests/notizen_stand.json
- fp:5a0b286131cd66f5d7ba06fb9e546445bd5d69a79a196f2b0397ed7d238b2b92  src/belege/dienst.py
- fp:147f242d65c7f9c42931ffbd59f1c438826d40fffb2cf00858c87ffa9f7e3566  src/belege/geraetelog.py
- fp:e97a7114944bed4d3c9c5d660385d99b5e9b25482e912058af3ae1edb10d042e  src/belege/texte_de.py
- fp:08ff09a6f7718de439012d6a9a78442799913d26dbde8a35398cc841aed55657  src/belege/web/app.js
- fp:602a57fe01494143f49ab9964428fb340091d3680904e4e3b61bf2c6b0f777d0  src/belege/web/spur.js
- fp:dae9e9f9a478699299d9a625bf2b58bdddaaf23ca46a8fa600b0ee3caf973f40  src/belege/web/sw.js
- fp:690f4f50d360ae3b47075dbe4c9a58b8a14cac4cf3f53aa5d5348342c6cb3257  tests/notizen_stand.json
