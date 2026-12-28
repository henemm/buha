# Adversary Dialog — geraete-fehler-melden
Spec: docs/specs/fast/geraete-fehler-melden.md
Datum: 2026-12-28 10:47

## Checkliste
- [x] **AC-1:** Given ein angemeldeter Browser (Chromium und WebKit) / When in der App ein nicht abgefangener Fehler und ein nicht abgefangener Promise-Fehler auftreten und danach eine Liste erfolgreich lädt / Then liegen beim Dienst je eine Zeile `fehler` (mit `app.js:<Zeile>` oder `spur.js:<Zeile>`, ohne vollen Pfad) und `ablehnung` mit der gekürzten Meldung, dazu eine Zeile `start`. — Beleg: 816 passed
- [x] **AC-2:** Given eine Anfrage an `/api/aufgaben`, deren Antwort der Test 6 s zurückhält / When die Seite dabei sichtbar ist / Then liegt beim Dienst nach dem nächsten Senden eine Zeile `haengt` mit Pfad `/api/aufgaben` und Dauer ≥ 5000 ms; eine Anfrage, die an der Zeitgrenze abbricht, steht als `anfrage` mit Ergebnis `zeitgrenze`. — Beleg: 816 passed
- [x] **AC-3:** Given eine Suche mit einem erfundenen Suchbegriff und Abrufe von Pfaden mit Beleg- und Zahlungskennungen / When die Zeilen beim Dienst ankommen / Then enthält keine gespeicherte Zeile den Suchbegriff, eine Kennung, eine Abfrage (`?`) oder eine E-Mail-Adresse; die Pfade stehen als `/api/zahlungen/{x}/suche` bzw. `/api/aufgaben/{x}/datei`. `spurPfad` und `spurText` erfüllen das auch für jede Route aus `dienst.app_bauen` (Test über die Routenliste). — Beleg: 816 passed
- [x] **AC-4:** Given der Dienst / When `POST /api/geraetelog` ohne Sitzung, mit fremder Herkunft oder mit einem Körper außerhalb der Grenzen (unbekannte Art, verschachtelte Angaben, zu langer Text, mehr als 500 Zeilen, falsches Gerät) kommt / Then antwortet er 401, 403 bzw. 400 und speichert nichts; mit Sitzung und gültigem Körper 200, dieselbe Zeile zweimal gesendet steht einmal da, und Zeilen älter als 60 Tage sind nach dem nächsten Speichern weg. — Beleg: 816 passed
- [x] **AC-5:** Given ein Browser, in dem `localStorage` jeden Zugriff verweigert, oder ein Dienst, der `/api/geraetelog` mit 500 beantwortet / When die App startet und Listen lädt / Then zeigt sie die Aufgaben wie sonst, ohne Fehlermeldung; Zeilen, deren Senden scheiterte (Netz, 401, 500), gehen beim nächsten gelungenen Senden mit hinauf, ein mit 400 abgewiesenes Paket hält spätere nicht auf. — Beleg: 816 passed
- [x] **AC-6:** Given mehr als 3000 Zeilen oder Zeilen älter als 7 Tage im Gerätespeicher / When die Spur geladen oder fortgeschrieben wird / Then bleiben nur die neuesten 3000 Zeilen der letzten 7 Tage, und die Nummer neuer Zeilen liegt über der zuletzt gesendeten. — Beleg: 816 passed

## Dialog

### Runde 1
**Adversary:** AC-1..6 neu belegen nach Merge 7dfd1d4; notiz.10 wörtlich, notiz.9 von #326, Stand-Datei, EIGENE, sw.js, Merge-Konfliktreste.
**Implementierer:** Gezielter Lauf test_geraetelog/test_spur/test_dienst/test_notizen/test_anmeldeseite: 816 passed. test_oberflaeche -k speichern/konto/version/wartet: 70 passed. texte_de.py:75 notiz.9 = #326-Satz, :73 notiz.8 unveraendert, :76-77 notiz.10 wörtlich mit Umlauten. notizen_stand.json endet mit ca3acbb13afb6f99 -> 10 = dienst.STAND_DER_APP (live). EIGENE (spur.js:60) = app,spur,sw,tastatur,installieren,viewport = ls src/belege/web/*.js; sw.js:17 hat /app/spur.js. app.js:8 spurStarten zuerst; bereit()/wartet()/offen/version.erst_speichern (#326) intakt, keine Konfliktmarker.
Code reference: src/belege/texte_de.py:76
Code reference: src/belege/web/spur.js:60
Code reference: src/belege/web/sw.js:17
Code reference: src/belege/web/app.js:8
Code reference: src/belege/dienst.py:1
Code reference: src/belege/geraetelog.py:1

### Runde 2
**Adversary:** Konfliktreste im Merge? Beide Merge-Seiten-Diffs (7dfd1d4^1, ^2) auf app.js geprüft: grep nach Markern leer; #326-Änderungen (bereit/wartet, version.erst_speichern, aria-disabled bei offen) vorhanden, spurStarten Zeile 8 vor allen Aufrufen.
**Implementierer:** Gezielte -k-Tests zu #326/Konto-Menü: 70 passed. Keine Funde.
Code reference: src/belege/web/app.js:2218

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Keine Tabelle angehängt; kein Sprachprofil konfiguriert (`precondition_origins.default_lang`).

## Verdict
**VERIFIED**

816 + 70 gezielte Tests grün, notiz.10/9/8, Stand, EIGENE, sw.js, Merge-Diff ohne Befund.

## Geprüfte Dateien

- sha256:24db2a950fbe7130ff388d6787705eb2303eb4af208f9df7ee5f9be3181b1d8f  src/belege/dienst.py
- sha256:b10324beed413404af843c06fc1dd68ce5f36bf56e1aa1ee8d3d6f80c39e38b0  src/belege/geraetelog.py
- sha256:1665c0314e5e635d085ba5060db05ffbd05b241ece47d50f93ec92ea9be0d2fd  src/belege/texte_de.py
- sha256:a5212dd216f41325d67fa4eff648fcc5a0d9a8c3bc987b30f7c9570337c1cbb3  src/belege/web/app.js
- sha256:75abaec742e9eb90631b463b51f60005138dcd555856340fc8364c980da3b260  src/belege/web/spur.js
- sha256:2953388c4b65956a5f3d7d407e484ae3fe92f1f0132842c0853bb89296e0f8a1  src/belege/web/sw.js

## Prüfbasis

- base: 8b65728cfcd482d136c00623900a5de140fde5e4
- blob:619ec95e61d187456562998b6c8bc676858e966a  src/belege/dienst.py
- blob:d29f51323203b2af3abfbbb09cf750087f81b354  src/belege/geraetelog.py
- blob:703a49fe3fd17079bbbd20ae64a3779ba148b9f1  src/belege/texte_de.py
- blob:dcafaa4a7fdb85c69e59e9ab350b395a65fbebc9  src/belege/web/app.js
- blob:0cf35a82991ad7e0c255b316a9b7ee22c58d3ba1  src/belege/web/spur.js
- blob:2b633cc992392eca3d6e3da6e48eae77930ee4dc  src/belege/web/sw.js
- fp:5a0b286131cd66f5d7ba06fb9e546445bd5d69a79a196f2b0397ed7d238b2b92  src/belege/dienst.py
- fp:147f242d65c7f9c42931ffbd59f1c438826d40fffb2cf00858c87ffa9f7e3566  src/belege/geraetelog.py
- fp:857f310d6cd561fceb01ab51fbdac2e912996c335f8a3967733105e9ec9807b3  src/belege/texte_de.py
- fp:08ff09a6f7718de439012d6a9a78442799913d26dbde8a35398cc841aed55657  src/belege/web/app.js
- fp:602a57fe01494143f49ab9964428fb340091d3680904e4e3b61bf2c6b0f777d0  src/belege/web/spur.js
- fp:dae9e9f9a478699299d9a625bf2b58bdddaaf23ca46a8fa600b0ee3caf973f40  src/belege/web/sw.js

## Verdict
**VERIFIED**

Nachprüfung ohne Befund.

## Geprüfte Dateien

- sha256:24db2a950fbe7130ff388d6787705eb2303eb4af208f9df7ee5f9be3181b1d8f  src/belege/dienst.py
- sha256:b10324beed413404af843c06fc1dd68ce5f36bf56e1aa1ee8d3d6f80c39e38b0  src/belege/geraetelog.py
- sha256:1665c0314e5e635d085ba5060db05ffbd05b241ece47d50f93ec92ea9be0d2fd  src/belege/texte_de.py
- sha256:a5212dd216f41325d67fa4eff648fcc5a0d9a8c3bc987b30f7c9570337c1cbb3  src/belege/web/app.js
- sha256:75abaec742e9eb90631b463b51f60005138dcd555856340fc8364c980da3b260  src/belege/web/spur.js
- sha256:2953388c4b65956a5f3d7d407e484ae3fe92f1f0132842c0853bb89296e0f8a1  src/belege/web/sw.js

## Prüfbasis

- base: 8b65728cfcd482d136c00623900a5de140fde5e4
- blob:619ec95e61d187456562998b6c8bc676858e966a  src/belege/dienst.py
- blob:d29f51323203b2af3abfbbb09cf750087f81b354  src/belege/geraetelog.py
- blob:703a49fe3fd17079bbbd20ae64a3779ba148b9f1  src/belege/texte_de.py
- blob:dcafaa4a7fdb85c69e59e9ab350b395a65fbebc9  src/belege/web/app.js
- blob:0cf35a82991ad7e0c255b316a9b7ee22c58d3ba1  src/belege/web/spur.js
- blob:2b633cc992392eca3d6e3da6e48eae77930ee4dc  src/belege/web/sw.js
- fp:5a0b286131cd66f5d7ba06fb9e546445bd5d69a79a196f2b0397ed7d238b2b92  src/belege/dienst.py
- fp:147f242d65c7f9c42931ffbd59f1c438826d40fffb2cf00858c87ffa9f7e3566  src/belege/geraetelog.py
- fp:857f310d6cd561fceb01ab51fbdac2e912996c335f8a3967733105e9ec9807b3  src/belege/texte_de.py
- fp:08ff09a6f7718de439012d6a9a78442799913d26dbde8a35398cc841aed55657  src/belege/web/app.js
- fp:602a57fe01494143f49ab9964428fb340091d3680904e4e3b61bf2c6b0f777d0  src/belege/web/spur.js
- fp:dae9e9f9a478699299d9a625bf2b58bdddaaf23ca46a8fa600b0ee3caf973f40  src/belege/web/sw.js
