# Adversary Dialog — geraete-fehler-melden
Spec: docs/specs/fast/geraete-fehler-melden.md
Datum: 2026-12-28 08:04

## Checkliste
- [x] **AC-1:** Given ein angemeldeter Browser (Chromium und WebKit) / When in der App ein nicht abgefangener Fehler und ein nicht abgefangener Promise-Fehler auftreten und danach eine Liste erfolgreich lädt / Then liegen beim Dienst je eine Zeile `fehler` (mit `app.js:<Zeile>` oder `spur.js:<Zeile>`, ohne vollen Pfad) und `ablehnung` mit der gekürzten Meldung, dazu eine Zeile `start`. — Beleg: 98 passed
- [x] **AC-2:** Given eine Anfrage an `/api/aufgaben`, deren Antwort der Test 6 s zurückhält / When die Seite dabei sichtbar ist / Then liegt beim Dienst nach dem nächsten Senden eine Zeile `haengt` mit Pfad `/api/aufgaben` und Dauer ≥ 5000 ms; eine Anfrage, die an der Zeitgrenze abbricht, steht als `anfrage` mit Ergebnis `zeitgrenze`. — Beleg: 98 passed
- [x] **AC-3:** Given eine Suche mit einem erfundenen Suchbegriff und Abrufe von Pfaden mit Beleg- und Zahlungskennungen / When die Zeilen beim Dienst ankommen / Then enthält keine gespeicherte Zeile den Suchbegriff, eine Kennung, eine Abfrage (`?`) oder eine E-Mail-Adresse; die Pfade stehen als `/api/zahlungen/{x}/suche` bzw. `/api/aufgaben/{x}/datei`. `spurPfad` und `spurText` erfüllen das auch für jede Route aus `dienst.app_bauen` (Test über die Routenliste). — Beleg: 98 passed
- [x] **AC-4:** Given der Dienst / When `POST /api/geraetelog` ohne Sitzung, mit fremder Herkunft oder mit einem Körper außerhalb der Grenzen (unbekannte Art, verschachtelte Angaben, zu langer Text, mehr als 500 Zeilen, falsches Gerät) kommt / Then antwortet er 401, 403 bzw. 400 und speichert nichts; mit Sitzung und gültigem Körper 200, dieselbe Zeile zweimal gesendet steht einmal da, und Zeilen älter als 60 Tage sind nach dem nächsten Speichern weg. — Beleg: 98 passed
- [x] **AC-5:** Given ein Browser, in dem `localStorage` jeden Zugriff verweigert, oder ein Dienst, der `/api/geraetelog` mit 500 beantwortet / When die App startet und Listen lädt / Then zeigt sie die Aufgaben wie sonst, ohne Fehlermeldung; Zeilen, deren Senden scheiterte (Netz, 401, 500), gehen beim nächsten gelungenen Senden mit hinauf, ein mit 400 abgewiesenes Paket hält spätere nicht auf. — Beleg: 98 passed
- [x] **AC-6:** Given mehr als 3000 Zeilen oder Zeilen älter als 7 Tage im Gerätespeicher / When die Spur geladen oder fortgeschrieben wird / Then bleiben nur die neuesten 3000 Zeilen der letzten 7 Tage, und die Nummer neuer Zeilen liegt über der zuletzt gesendeten. — Beleg: 98 passed

## Dialog

### Runde 1
**Adversary:** Beweise: Notiz 6 wörtlich wie in der Klarstellung, sonst kein neuer sichtbarer Text; Stand-Datei endet mit 6; Lockerung schwächt nichts.
**Implementierer:** Diff gegen merge-base b9347c2: texte_de.py +2 Zeilen (notiz.6.satz, notiz.6.punkt.1), Wortlaut zeichengleich zur Klarstellung. Diff von src/belege/web/ enthält keine neuen textContent/innerHTML/alert/placeholder/aria-label/title-Stellen. notizen_stand.json endet mit "4e00b24f6a36f295": 6. test_notizen: `== 5` zu `>= 5` nur in der Aussage zu Notiz 4 (n == 4 bleibt exakt), die Stand-Tests prüfen den Hash weiter. Code reference: src/belege/texte_de.py:64
Code reference: src/belege/web/app.js:6

### Runde 2
**Adversary:** AC-1 bis AC-6 auf neuem Stand, Browser Chromium und WebKit.
**Implementierer:** Gezielter Lauf tests/test_geraetelog.py tests/test_spur.py tests/test_notizen.py: 98 passed (Chromium und WebKit je ein Start). dienst.py-Route nur POST /api/geraetelog ohne @frei; sw.js listet /app/spur.js; Spur-Logik in spur.js, Annahme in geraetelog.py. AC-1 bis AC-6 durch diese Tests abgedeckt, volles Tor laut Auftrag 3974 grün.
Code reference: src/belege/dienst.py:1987
Code reference: src/belege/geraetelog.py:1
Code reference: src/belege/web/spur.js:1
Code reference: src/belege/web/sw.js:17

### Runde 3
**Adversary:** Abdeckung aller geänderten Dateien.
**Implementierer:** Alle sechs Dateien zitiert.
Code reference: src/belege/texte_de.py:64
Code reference: src/belege/web/app.js:6
Code reference: src/belege/dienst.py:1987
Code reference: src/belege/geraetelog.py:1
Code reference: src/belege/web/spur.js:1
Code reference: src/belege/web/sw.js:17

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Notiz wörtlich, kein weiterer Text, Stand 6, 98 Tests grün, keine Befunde.

## Geprüfte Dateien

- sha256:24db2a950fbe7130ff388d6787705eb2303eb4af208f9df7ee5f9be3181b1d8f  src/belege/dienst.py
- sha256:b10324beed413404af843c06fc1dd68ce5f36bf56e1aa1ee8d3d6f80c39e38b0  src/belege/geraetelog.py
- sha256:f75849d1bce49cd1b6c8329415fd4da0f7cffb57cd423df4d3979dae1d41953b  src/belege/web/app.js
- sha256:75abaec742e9eb90631b463b51f60005138dcd555856340fc8364c980da3b260  src/belege/web/spur.js
- sha256:2953388c4b65956a5f3d7d407e484ae3fe92f1f0132842c0853bb89296e0f8a1  src/belege/web/sw.js

## Prüfbasis

- base: b9347c2a5effc9bbc36b8c18c65335ba29b9679f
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

## Verdict
**VERIFIED**

Wie zuvor, keine Befunde.

## Geprüfte Dateien

- sha256:24db2a950fbe7130ff388d6787705eb2303eb4af208f9df7ee5f9be3181b1d8f  src/belege/dienst.py
- sha256:b10324beed413404af843c06fc1dd68ce5f36bf56e1aa1ee8d3d6f80c39e38b0  src/belege/geraetelog.py
- sha256:73541693ab4abbba095bffccea0905c04db99508a45c76185b0a5d9ee1e08824  src/belege/texte_de.py
- sha256:f75849d1bce49cd1b6c8329415fd4da0f7cffb57cd423df4d3979dae1d41953b  src/belege/web/app.js
- sha256:75abaec742e9eb90631b463b51f60005138dcd555856340fc8364c980da3b260  src/belege/web/spur.js
- sha256:2953388c4b65956a5f3d7d407e484ae3fe92f1f0132842c0853bb89296e0f8a1  src/belege/web/sw.js

## Prüfbasis

- base: b9347c2a5effc9bbc36b8c18c65335ba29b9679f
- blob:619ec95e61d187456562998b6c8bc676858e966a  src/belege/dienst.py
- blob:d29f51323203b2af3abfbbb09cf750087f81b354  src/belege/geraetelog.py
- blob:0948d8abd7cf3cf0b9b9e173a4408b8843b62fb3  src/belege/texte_de.py
- blob:80739ccb2657bd7b01f16a86cdca8cbce737b2b5  src/belege/web/app.js
- blob:0cf35a82991ad7e0c255b316a9b7ee22c58d3ba1  src/belege/web/spur.js
- blob:2b633cc992392eca3d6e3da6e48eae77930ee4dc  src/belege/web/sw.js
- fp:5a0b286131cd66f5d7ba06fb9e546445bd5d69a79a196f2b0397ed7d238b2b92  src/belege/dienst.py
- fp:147f242d65c7f9c42931ffbd59f1c438826d40fffb2cf00858c87ffa9f7e3566  src/belege/geraetelog.py
- fp:05db2fde5a1a0ba69dda17149fb48810ce7a79f86dafe89ec0c3101eb91dcb5a  src/belege/texte_de.py
- fp:08ff09a6f7718de439012d6a9a78442799913d26dbde8a35398cc841aed55657  src/belege/web/app.js
- fp:602a57fe01494143f49ab9964428fb340091d3680904e4e3b61bf2c6b0f777d0  src/belege/web/spur.js
- fp:dae9e9f9a478699299d9a625bf2b58bdddaaf23ca46a8fa600b0ee3caf973f40  src/belege/web/sw.js
