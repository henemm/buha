# Adversary Dialog — geraete-fehler-melden
Spec: docs/specs/fast/geraete-fehler-melden.md
Datum: 2026-12-28 09:18

## Checkliste
- [x] **AC-1:** Given ein angemeldeter Browser (Chromium und WebKit) / When in der App ein nicht abgefangener Fehler und ein nicht abgefangener Promise-Fehler auftreten und danach eine Liste erfolgreich lädt / Then liegen beim Dienst je eine Zeile `fehler` (mit `app.js:<Zeile>` oder `spur.js:<Zeile>`, ohne vollen Pfad) und `ablehnung` mit der gekürzten Meldung, dazu eine Zeile `start`. — Beleg: 4014 passed, 12 skipped, 0 failed
- [x] **AC-2:** Given eine Anfrage an `/api/aufgaben`, deren Antwort der Test 6 s zurückhält / When die Seite dabei sichtbar ist / Then liegt beim Dienst nach dem nächsten Senden eine Zeile `haengt` mit Pfad `/api/aufgaben` und Dauer ≥ 5000 ms; eine Anfrage, die an der Zeitgrenze abbricht, steht als `anfrage` mit Ergebnis `zeitgrenze`. — Beleg: 4014 passed, 12 skipped, 0 failed
- [x] **AC-3:** Given eine Suche mit einem erfundenen Suchbegriff und Abrufe von Pfaden mit Beleg- und Zahlungskennungen / When die Zeilen beim Dienst ankommen / Then enthält keine gespeicherte Zeile den Suchbegriff, eine Kennung, eine Abfrage (`?`) oder eine E-Mail-Adresse; die Pfade stehen als `/api/zahlungen/{x}/suche` bzw. `/api/aufgaben/{x}/datei`. `spurPfad` und `spurText` erfüllen das auch für jede Route aus `dienst.app_bauen` (Test über die Routenliste). — Beleg: 4014 passed, 12 skipped, 0 failed
- [x] **AC-4:** Given der Dienst / When `POST /api/geraetelog` ohne Sitzung, mit fremder Herkunft oder mit einem Körper außerhalb der Grenzen (unbekannte Art, verschachtelte Angaben, zu langer Text, mehr als 500 Zeilen, falsches Gerät) kommt / Then antwortet er 401, 403 bzw. 400 und speichert nichts; mit Sitzung und gültigem Körper 200, dieselbe Zeile zweimal gesendet steht einmal da, und Zeilen älter als 60 Tage sind nach dem nächsten Speichern weg. — Beleg: 4014 passed, 12 skipped, 0 failed
- [x] **AC-5:** Given ein Browser, in dem `localStorage` jeden Zugriff verweigert, oder ein Dienst, der `/api/geraetelog` mit 500 beantwortet / When die App startet und Listen lädt / Then zeigt sie die Aufgaben wie sonst, ohne Fehlermeldung; Zeilen, deren Senden scheiterte (Netz, 401, 500), gehen beim nächsten gelungenen Senden mit hinauf, ein mit 400 abgewiesenes Paket hält spätere nicht auf. — Beleg: 4014 passed, 12 skipped, 0 failed
- [x] **AC-6:** Given mehr als 3000 Zeilen oder Zeilen älter als 7 Tage im Gerätespeicher / When die Spur geladen oder fortgeschrieben wird / Then bleiben nur die neuesten 3000 Zeilen der letzten 7 Tage, und die Nummer neuer Zeilen liegt über der zuletzt gesendeten. — Beleg: 4014 passed, 12 skipped, 0 failed

## Dialog

### Runde 1
**Adversary:** Beweis für AC-1..AC-6 gefordert, nicht nur Behauptung; Gesamtlauf der Suite.
**Implementierer:** qa_gate --run: 4014 passed, 12 skipped, 0 failed (Chromium+WebKit-Tests in tests/test_spur.py für AC-1/2/3/5/6, tests/test_geraetelog.py für AC-4). Router-Eintrag POST /api/geraetelog ohne @frei.
Code reference: src/belege/dienst.py:80
Code reference: src/belege/geraetelog.py:58
Code reference: src/belege/web/spur.js:23

### Runde 2
**Adversary:** Grenzfälle und Nachprüfung zum neuen Hauptstand: pruefen mit s=2^63, s=True, k als Liste, Surrogat in d, verschachteltes d, leere Zeilenliste; Notiz 8 wörtlich; Stand-Datei; Skriptliste (installieren.js ist neu im Hauptstand).
**Implementierer/Beleg:** Direktaufruf: pruefen gültig True; alle übrigen sechs Fälle False (kein 500-Pfad). texte_de.py:68-69 notiz.8.satz und notiz.8.punkt.1 wörtlich wie Klarstellung, Diff gegen origin/main fügt nur diese zwei Texte hinzu. notizen_stand.json endet mit "53813adc42344a37": 8; dienst.STAND_DER_APP == 53813adc42344a37. EIGENE in spur.js:60 enthält alle sechs Skripte (app, spur, sw, tastatur, installieren, viewport) = glob web/*.js; Test test_spur.py:247 hält das gleich. sw.js führt /app/spur.js. app.js ruft spurStarten als Erstes (Zeile 8).
Code reference: src/belege/texte_de.py:68
Code reference: src/belege/web/sw.js:17
Code reference: src/belege/web/app.js:8

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

4014 passed, 0 failed; alle AC und beide Zusatzpunkte belegt, keine Befunde.

## Geprüfte Dateien

- sha256:24db2a950fbe7130ff388d6787705eb2303eb4af208f9df7ee5f9be3181b1d8f  src/belege/dienst.py
- sha256:b10324beed413404af843c06fc1dd68ce5f36bf56e1aa1ee8d3d6f80c39e38b0  src/belege/geraetelog.py
- sha256:42b575db048fd8e37194fe3526a03cee5f7e787c23db390074850e317e02b314  src/belege/texte_de.py
- sha256:69165725e961bdf83ed97e139c9e2fb329764fedef5a41cc8715a5bd7faabc41  src/belege/web/app.js
- sha256:75abaec742e9eb90631b463b51f60005138dcd555856340fc8364c980da3b260  src/belege/web/spur.js
- sha256:2953388c4b65956a5f3d7d407e484ae3fe92f1f0132842c0853bb89296e0f8a1  src/belege/web/sw.js

## Prüfbasis

- base: 41774656fcd57fddeaa9a7c025bf705353f3a306
- blob:619ec95e61d187456562998b6c8bc676858e966a  src/belege/dienst.py
- blob:d29f51323203b2af3abfbbb09cf750087f81b354  src/belege/geraetelog.py
- blob:e337294f37ca32033daca41699a185769fb24400  src/belege/texte_de.py
- blob:3e6ce9724fb4fa6fdd4febc71bae2f355405ec38  src/belege/web/app.js
- blob:0cf35a82991ad7e0c255b316a9b7ee22c58d3ba1  src/belege/web/spur.js
- blob:2b633cc992392eca3d6e3da6e48eae77930ee4dc  src/belege/web/sw.js
- fp:5a0b286131cd66f5d7ba06fb9e546445bd5d69a79a196f2b0397ed7d238b2b92  src/belege/dienst.py
- fp:147f242d65c7f9c42931ffbd59f1c438826d40fffb2cf00858c87ffa9f7e3566  src/belege/geraetelog.py
- fp:09ed82c25f8759e77142f81dad82cb48a8d59bf95ea14a2522b1036d76ebf39f  src/belege/texte_de.py
- fp:08ff09a6f7718de439012d6a9a78442799913d26dbde8a35398cc841aed55657  src/belege/web/app.js
- fp:602a57fe01494143f49ab9964428fb340091d3680904e4e3b61bf2c6b0f777d0  src/belege/web/spur.js
- fp:dae9e9f9a478699299d9a625bf2b58bdddaaf23ca46a8fa600b0ee3caf973f40  src/belege/web/sw.js
