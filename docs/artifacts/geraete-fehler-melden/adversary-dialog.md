# Adversary Dialog — geraete-fehler-melden
Spec: docs/specs/fast/geraete-fehler-melden.md
Datum: 2026-12-28 08:49

## Checkliste
- [x] **AC-1:** Given ein angemeldeter Browser (Chromium und WebKit) / When in der App ein nicht abgefangener Fehler und ein nicht abgefangener Promise-Fehler auftreten und danach eine Liste erfolgreich lädt / Then liegen beim Dienst je eine Zeile `fehler` (mit `app.js:<Zeile>` oder `spur.js:<Zeile>`, ohne vollen Pfad) und `ablehnung` mit der gekürzten Meldung, dazu eine Zeile `start`. — Beleg: 4011 passed, 12 skipped, 0 failed
- [x] **AC-2:** Given eine Anfrage an `/api/aufgaben`, deren Antwort der Test 6 s zurückhält / When die Seite dabei sichtbar ist / Then liegt beim Dienst nach dem nächsten Senden eine Zeile `haengt` mit Pfad `/api/aufgaben` und Dauer ≥ 5000 ms; eine Anfrage, die an der Zeitgrenze abbricht, steht als `anfrage` mit Ergebnis `zeitgrenze`. — Beleg: 4011 passed, 12 skipped, 0 failed
- [x] **AC-3:** Given eine Suche mit einem erfundenen Suchbegriff und Abrufe von Pfaden mit Beleg- und Zahlungskennungen / When die Zeilen beim Dienst ankommen / Then enthält keine gespeicherte Zeile den Suchbegriff, eine Kennung, eine Abfrage (`?`) oder eine E-Mail-Adresse; die Pfade stehen als `/api/zahlungen/{x}/suche` bzw. `/api/aufgaben/{x}/datei`. `spurPfad` und `spurText` erfüllen das auch für jede Route aus `dienst.app_bauen` (Test über die Routenliste). — Beleg: 4011 passed, 12 skipped, 0 failed
- [x] **AC-4:** Given der Dienst / When `POST /api/geraetelog` ohne Sitzung, mit fremder Herkunft oder mit einem Körper außerhalb der Grenzen (unbekannte Art, verschachtelte Angaben, zu langer Text, mehr als 500 Zeilen, falsches Gerät) kommt / Then antwortet er 401, 403 bzw. 400 und speichert nichts; mit Sitzung und gültigem Körper 200, dieselbe Zeile zweimal gesendet steht einmal da, und Zeilen älter als 60 Tage sind nach dem nächsten Speichern weg. — Beleg: 4011 passed, 12 skipped, 0 failed
- [x] **AC-5:** Given ein Browser, in dem `localStorage` jeden Zugriff verweigert, oder ein Dienst, der `/api/geraetelog` mit 500 beantwortet / When die App startet und Listen lädt / Then zeigt sie die Aufgaben wie sonst, ohne Fehlermeldung; Zeilen, deren Senden scheiterte (Netz, 401, 500), gehen beim nächsten gelungenen Senden mit hinauf, ein mit 400 abgewiesenes Paket hält spätere nicht auf. — Beleg: 4011 passed, 12 skipped, 0 failed
- [x] **AC-6:** Given mehr als 3000 Zeilen oder Zeilen älter als 7 Tage im Gerätespeicher / When die Spur geladen oder fortgeschrieben wird / Then bleiben nur die neuesten 3000 Zeilen der letzten 7 Tage, und die Nummer neuer Zeilen liegt über der zuletzt gesendeten. — Beleg: 4011 passed, 12 skipped, 0 failed

## Dialog

### Runde 1
**Adversary:** Nach Neuaufsetzen auf origin/main (#254): AC-1..AC-6 weiter belegt? Gesamtlauf qa_gate --run: 4011 passed, 12 skipped, 0 failed (Chromium+WebKit via Fixture). AC-1/2/3/5/6 in tests/test_spur.py, AC-4 in tests/test_geraetelog.py, alle grün.
**Implementierer:** Beleg bleibt: Code reference: src/belege/web/spur.js:60 (EIGENE = 6 Skripte, gleich ls src/belege/web/*.js: app, installieren, spur, sw, tastatur, viewport).

### Runde 2
**Adversary:** Gelten Spur-Anbindung und Datenschutz für #254-Anfragen (Beleg prüfen/ablegen/hochladen)? Dateiname darf nicht in die Spur.
**Implementierer:** app.js:6-8 spurStarten als Erstes; app.js:19-36 anfrage() ruft spurAnfrage(pfad) (nur Pfad, Dateiname geht nur im Kopf X-Dateiname, app.js:1175/1272, nicht in der Spur); /api/beleg/pruefen und /ablegen stehen in der Wortliste (spur.js:11), Test über die Routenliste (test_spur.py:203) grün. Senden: app.js:41-45 höchstens je 60 s, Sendeanfrage mit mitschreiben=false.
Notiz: texte_de.py:67-68 notiz.7.satz/punkt.1 wörtlich wie Klarstellung 28.12.; notiz.6 gehört #254 (texte_de.py:64-66); tests/notizen_stand.json endet mit ...b510a639cb2bcff5:6, ad4ff5918fd9a367:7; kein weiterer neuer Text (Diff texte_de.py +2 Zeilen).

### Runde 3
**Adversary:** Belege je geänderter Datei.
**Implementierer:** Zusätzlich zu den Nachweisen oben, je Datei:
Code reference: src/belege/dienst.py:2081
Code reference: src/belege/geraetelog.py:1
Code reference: src/belege/texte_de.py:67
Code reference: src/belege/web/app.js:8
Code reference: src/belege/web/spur.js:60
Code reference: src/belege/web/sw.js:1
Befunde: keine; Notizen, Anbindung, EIGENE, Suite (4011 passed, 12 skipped) bestätigt.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Suite grün (4011 passed, 12 skipped, 0 failed), alle Punkte belegt.

## Verdict
**VERIFIED**

Alle Punkte belegt, keine Befunde.

## Geprüfte Dateien

- sha256:24db2a950fbe7130ff388d6787705eb2303eb4af208f9df7ee5f9be3181b1d8f  src/belege/dienst.py
- sha256:b10324beed413404af843c06fc1dd68ce5f36bf56e1aa1ee8d3d6f80c39e38b0  src/belege/geraetelog.py
- sha256:e685ec285b6c0aa09abd9ed8f714e8e17c55bed158fdb82b9ad43db8c28c9bc8  src/belege/texte_de.py
- sha256:74d0af2e75cc96652f4bff2fab694f7419ad6131abd7065033734603ff9e9d22  src/belege/web/app.js
- sha256:75abaec742e9eb90631b463b51f60005138dcd555856340fc8364c980da3b260  src/belege/web/spur.js
- sha256:2953388c4b65956a5f3d7d407e484ae3fe92f1f0132842c0853bb89296e0f8a1  src/belege/web/sw.js

## Prüfbasis

- base: 6c991710f070a79ae29379b76093d88e2e84a091
- blob:619ec95e61d187456562998b6c8bc676858e966a  src/belege/dienst.py
- blob:d29f51323203b2af3abfbbb09cf750087f81b354  src/belege/geraetelog.py
- blob:9952d857772f4e3b223129d6711da9eccba82294  src/belege/texte_de.py
- blob:1c9a0216ee8194c2df429583b2953deae638e72f  src/belege/web/app.js
- blob:0cf35a82991ad7e0c255b316a9b7ee22c58d3ba1  src/belege/web/spur.js
- blob:2b633cc992392eca3d6e3da6e48eae77930ee4dc  src/belege/web/sw.js
- fp:5a0b286131cd66f5d7ba06fb9e546445bd5d69a79a196f2b0397ed7d238b2b92  src/belege/dienst.py
- fp:147f242d65c7f9c42931ffbd59f1c438826d40fffb2cf00858c87ffa9f7e3566  src/belege/geraetelog.py
- fp:cdee0cdfa21f55e92e4c078a6b3243247936523602360f4364cfe0033def0a60  src/belege/texte_de.py
- fp:08ff09a6f7718de439012d6a9a78442799913d26dbde8a35398cc841aed55657  src/belege/web/app.js
- fp:602a57fe01494143f49ab9964428fb340091d3680904e4e3b61bf2c6b0f777d0  src/belege/web/spur.js
- fp:dae9e9f9a478699299d9a625bf2b58bdddaaf23ca46a8fa600b0ee3caf973f40  src/belege/web/sw.js
