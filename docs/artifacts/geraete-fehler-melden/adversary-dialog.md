# Adversary Dialog — geraete-fehler-melden
Spec: docs/specs/fast/geraete-fehler-melden.md
Datum: 2026-12-28 11:36

## Checkliste
- [x] **AC-1:** Given ein angemeldeter Browser (Chromium und WebKit) / When in der App ein nicht abgefangener Fehler und ein nicht abgefangener Promise-Fehler auftreten und danach eine Liste erfolgreich lädt / Then liegen beim Dienst je eine Zeile `fehler` (mit `app.js:<Zeile>` oder `spur.js:<Zeile>`, ohne vollen Pfad) und `ablehnung` mit der gekürzten Meldung, dazu eine Zeile `start`. — Beleg: 816 passed
- [x] **AC-2:** Given eine Anfrage an `/api/aufgaben`, deren Antwort der Test 6 s zurückhält / When die Seite dabei sichtbar ist / Then liegt beim Dienst nach dem nächsten Senden eine Zeile `haengt` mit Pfad `/api/aufgaben` und Dauer ≥ 5000 ms; eine Anfrage, die an der Zeitgrenze abbricht, steht als `anfrage` mit Ergebnis `zeitgrenze`. — Beleg: 816 passed
- [x] **AC-3:** Given eine Suche mit einem erfundenen Suchbegriff und Abrufe von Pfaden mit Beleg- und Zahlungskennungen / When die Zeilen beim Dienst ankommen / Then enthält keine gespeicherte Zeile den Suchbegriff, eine Kennung, eine Abfrage (`?`) oder eine E-Mail-Adresse; die Pfade stehen als `/api/zahlungen/{x}/suche` bzw. `/api/aufgaben/{x}/datei`. `spurPfad` und `spurText` erfüllen das auch für jede Route aus `dienst.app_bauen` (Test über die Routenliste). — Beleg: 816 passed
- [x] **AC-4:** Given der Dienst / When `POST /api/geraetelog` ohne Sitzung, mit fremder Herkunft oder mit einem Körper außerhalb der Grenzen (unbekannte Art, verschachtelte Angaben, zu langer Text, mehr als 500 Zeilen, falsches Gerät) kommt / Then antwortet er 401, 403 bzw. 400 und speichert nichts; mit Sitzung und gültigem Körper 200, dieselbe Zeile zweimal gesendet steht einmal da, und Zeilen älter als 60 Tage sind nach dem nächsten Speichern weg. — Beleg: 816 passed
- [x] **AC-5:** Given ein Browser, in dem `localStorage` jeden Zugriff verweigert, oder ein Dienst, der `/api/geraetelog` mit 500 beantwortet / When die App startet und Listen lädt / Then zeigt sie die Aufgaben wie sonst, ohne Fehlermeldung; Zeilen, deren Senden scheiterte (Netz, 401, 500), gehen beim nächsten gelungenen Senden mit hinauf, ein mit 400 abgewiesenes Paket hält spätere nicht auf. — Beleg: 816 passed
- [x] **AC-6:** Given mehr als 3000 Zeilen oder Zeilen älter als 7 Tage im Gerätespeicher / When die Spur geladen oder fortgeschrieben wird / Then bleiben nur die neuesten 3000 Zeilen der letzten 7 Tage, und die Nummer neuer Zeilen liegt über der zuletzt gesendeten. — Beleg: 816 passed

## Dialog

### Runde 1
**Adversary:** Beweise AC-1..AC-6 nach Merge 3157ce6 (#317), notiz.11, Stand-Hash, EIGENE, Mergereste.
**Implementierer:** Gezielter Lauf test_geraetelog, test_spur, test_dienst, test_notizen, test_anmeldeseite: 816 passed. test_oberflaeche -k installier/hinweis/konto/neu: 189 passed. STAND_DER_APP live = 8afe15022a21b856, in tests/notizen_stand.json mit 11, davor 86d80ee9aa0dca3d: 10. texte_de.py: notiz.10.satz (#317), notiz.11.satz/punkt.1 wörtlich, keine notiz.10.punkt-Reste. EIGENE in spur.js = 6 Dateien = Dateisystem unter src/belege/web; sw.js enthält /app/spur.js. app.js: spurStarten Zeile 8, hinweiseZeigen() Zeile 1076 intakt; keine Konfliktmarker.
Code reference: src/belege/web/spur.js:60
Code reference: src/belege/texte_de.py:77
Code reference: src/belege/web/app.js:1076
Code reference: src/belege/web/sw.js:17
Code reference: src/belege/dienst.py:1
Code reference: src/belege/geraetelog.py:1
Code reference: src/belege/web/installieren.js:1
Code reference: src/belege/web/app.css:1
Code reference: tests/notizen_stand.json:1
Code reference: tests/test_spur.py:1
Code reference: tests/test_geraetelog.py:1
Code reference: tests/test_dienst.py:1
Code reference: tests/test_notizen.py:1
Code reference: tests/test_anmeldeseite.py:1
Code reference: tests/test_oberflaeche.py:1

### Runde 2
**Adversary:** Merge-Diffs prüfen: kommt #317 oder #286 irgendwo doppelt/verloren vor?
**Implementierer:** Diff 3157ce6^1..3157ce6 zeigt nur die #317-Seite (app.js +1 Zeile hinweiseZeigen in hinweisSenden, texte_de Umbenennung 10->11, notizen_stand 11); Diff ^2..: #286-Seite (spur.js, geraetelog.py, sw.js). Keine Konfliktmarker per grep in src, tests, docs/specs. Stand-Hash live 8afe15022a21b856 = Dateieintrag Nummer 11.
Code reference: src/belege/web/app.js:1076
Code reference: src/belege/texte_de.py:78

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

816 + 189 gezielte Tests grün, Merge sauber, notiz.11 wörtlich, Stand-Datei aktuell.

## Geprüfte Dateien

- sha256:24db2a950fbe7130ff388d6787705eb2303eb4af208f9df7ee5f9be3181b1d8f  src/belege/dienst.py
- sha256:b10324beed413404af843c06fc1dd68ce5f36bf56e1aa1ee8d3d6f80c39e38b0  src/belege/geraetelog.py
- sha256:f1d2be5604800af773a7cbb5c8bc79a80a29e78697d9c439334a5df608f13971  src/belege/texte_de.py
- sha256:00aa7ff5ad54ef841d8ed0f99d657c90543d1db93410fb1ca54a3600777fdbde  src/belege/web/app.css
- sha256:f6ecc57a75e8e641a0bc36f565c783852df2ce94396a7ac53dfe9185cea46089  src/belege/web/app.js
- sha256:922e7a9065a15893d173b9d53f5695907638241937ad69bda4e02b8804a9a49f  src/belege/web/installieren.js
- sha256:75abaec742e9eb90631b463b51f60005138dcd555856340fc8364c980da3b260  src/belege/web/spur.js
- sha256:2953388c4b65956a5f3d7d407e484ae3fe92f1f0132842c0853bb89296e0f8a1  src/belege/web/sw.js
- sha256:98c4cd7d362d0fd4fc18b9db4f38707f3fbe77330bb6e07c35e9524536ed1657  tests/notizen_stand.json
- sha256:320429b02e8423df2806eca9eb83134e62f4bc05a88738f12fbf73d27d227c94  tests/test_anmeldeseite.py
- sha256:811fbd5fb707060f6c97723ff21df2ffa66d7777d33ab672264fe22ee9f2768d  tests/test_dienst.py
- sha256:49b5815eb49af8a0b8926f5789ebddbec8289ccd3af670717f900c6c47e0706c  tests/test_geraetelog.py
- sha256:34f19186c757a8e0d4c1461eebfc005bac901ffa3c43a6ec37dd4f28528e6fbd  tests/test_notizen.py
- sha256:b2c821b2608540654fe17e49843134bd75ef9298d0bed32ca7d0bf9c134bf9c2  tests/test_oberflaeche.py
- sha256:8b76ad69938568025ba9a32b908555662a02a03ce7a87ded58a343d64792c2e2  tests/test_spur.py

## Prüfbasis

- base: 533ab12e1d58bba2d28ae0a153b6849ca8896ae9
- blob:619ec95e61d187456562998b6c8bc676858e966a  src/belege/dienst.py
- blob:d29f51323203b2af3abfbbb09cf750087f81b354  src/belege/geraetelog.py
- blob:b229557872db5658aaa318f9028d3e77cb60f925  src/belege/texte_de.py
- blob:1cdd42b5fbe756cc5ae1240c789232c063a84fc0  src/belege/web/app.css
- blob:e2ced03076899e810eff637756b428c0cd5d3943  src/belege/web/app.js
- blob:5c1d2e61c111bb3e0c740449369c49f296820e60  src/belege/web/installieren.js
- blob:0cf35a82991ad7e0c255b316a9b7ee22c58d3ba1  src/belege/web/spur.js
- blob:2b633cc992392eca3d6e3da6e48eae77930ee4dc  src/belege/web/sw.js
- blob:0fc42d68cda73da93fd671468a5df853370675e8  tests/notizen_stand.json
- blob:823c3a7edef18c2c91e50bb971b08d7377be4592  tests/test_anmeldeseite.py
- blob:ce9ef812464bb2370078dd57a7f76f8444ae82bb  tests/test_dienst.py
- blob:a9f7f2a401e38e1829362034172f71a7f571cea9  tests/test_geraetelog.py
- blob:3963fac3195800ee92602682f6345a9f4ec422b4  tests/test_notizen.py
- blob:b0fa721cf2538aba461ee9d35a94304e01a35979  tests/test_oberflaeche.py
- blob:b8d638f26a40a2d58ba4a40c4138bb5d7a5c4cb3  tests/test_spur.py
- fp:5a0b286131cd66f5d7ba06fb9e546445bd5d69a79a196f2b0397ed7d238b2b92  src/belege/dienst.py
- fp:147f242d65c7f9c42931ffbd59f1c438826d40fffb2cf00858c87ffa9f7e3566  src/belege/geraetelog.py
- fp:7fbf114d96c171ac9b64331b7b7e3b9f82e1dae426a8eb66fc58e5795e6a09ff  src/belege/texte_de.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  src/belege/web/app.css
- fp:08ff09a6f7718de439012d6a9a78442799913d26dbde8a35398cc841aed55657  src/belege/web/app.js
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  src/belege/web/installieren.js
- fp:602a57fe01494143f49ab9964428fb340091d3680904e4e3b61bf2c6b0f777d0  src/belege/web/spur.js
- fp:dae9e9f9a478699299d9a625bf2b58bdddaaf23ca46a8fa600b0ee3caf973f40  src/belege/web/sw.js
- fp:2e025a67146718469b215940aa832e135845e44c00a481341c77db4254a8d57e  tests/notizen_stand.json
- fp:125b231c60eebc954699de9e3aa2623940ecd1fb4d85bf33cbf9da31d96d8fd3  tests/test_anmeldeseite.py
- fp:c05a615a4dcdfa8a74aa45ecf2211825afb9dc5ed1b626eab4eced7f68ca093b  tests/test_dienst.py
- fp:2faa28b97bc822da951059cdd93b9d23586e14a7329ba39d30082365484b8055  tests/test_geraetelog.py
- fp:0ffc43321096b051494876e017a8241774766c4f97c050d6c86443f668591898  tests/test_notizen.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  tests/test_oberflaeche.py
- fp:d382a935dd38cdd808a5c1cc184c1c754c718b6b4c69a57b5bd8a009cf72415e  tests/test_spur.py

## Verdict
**VERIFIED**

Nach zweiter Runde unverändert VERIFIED.

## Geprüfte Dateien

- sha256:24db2a950fbe7130ff388d6787705eb2303eb4af208f9df7ee5f9be3181b1d8f  src/belege/dienst.py
- sha256:b10324beed413404af843c06fc1dd68ce5f36bf56e1aa1ee8d3d6f80c39e38b0  src/belege/geraetelog.py
- sha256:f1d2be5604800af773a7cbb5c8bc79a80a29e78697d9c439334a5df608f13971  src/belege/texte_de.py
- sha256:00aa7ff5ad54ef841d8ed0f99d657c90543d1db93410fb1ca54a3600777fdbde  src/belege/web/app.css
- sha256:f6ecc57a75e8e641a0bc36f565c783852df2ce94396a7ac53dfe9185cea46089  src/belege/web/app.js
- sha256:922e7a9065a15893d173b9d53f5695907638241937ad69bda4e02b8804a9a49f  src/belege/web/installieren.js
- sha256:75abaec742e9eb90631b463b51f60005138dcd555856340fc8364c980da3b260  src/belege/web/spur.js
- sha256:2953388c4b65956a5f3d7d407e484ae3fe92f1f0132842c0853bb89296e0f8a1  src/belege/web/sw.js
- sha256:98c4cd7d362d0fd4fc18b9db4f38707f3fbe77330bb6e07c35e9524536ed1657  tests/notizen_stand.json
- sha256:320429b02e8423df2806eca9eb83134e62f4bc05a88738f12fbf73d27d227c94  tests/test_anmeldeseite.py
- sha256:811fbd5fb707060f6c97723ff21df2ffa66d7777d33ab672264fe22ee9f2768d  tests/test_dienst.py
- sha256:49b5815eb49af8a0b8926f5789ebddbec8289ccd3af670717f900c6c47e0706c  tests/test_geraetelog.py
- sha256:34f19186c757a8e0d4c1461eebfc005bac901ffa3c43a6ec37dd4f28528e6fbd  tests/test_notizen.py
- sha256:b2c821b2608540654fe17e49843134bd75ef9298d0bed32ca7d0bf9c134bf9c2  tests/test_oberflaeche.py
- sha256:8b76ad69938568025ba9a32b908555662a02a03ce7a87ded58a343d64792c2e2  tests/test_spur.py

## Prüfbasis

- base: 533ab12e1d58bba2d28ae0a153b6849ca8896ae9
- blob:619ec95e61d187456562998b6c8bc676858e966a  src/belege/dienst.py
- blob:d29f51323203b2af3abfbbb09cf750087f81b354  src/belege/geraetelog.py
- blob:b229557872db5658aaa318f9028d3e77cb60f925  src/belege/texte_de.py
- blob:1cdd42b5fbe756cc5ae1240c789232c063a84fc0  src/belege/web/app.css
- blob:e2ced03076899e810eff637756b428c0cd5d3943  src/belege/web/app.js
- blob:5c1d2e61c111bb3e0c740449369c49f296820e60  src/belege/web/installieren.js
- blob:0cf35a82991ad7e0c255b316a9b7ee22c58d3ba1  src/belege/web/spur.js
- blob:2b633cc992392eca3d6e3da6e48eae77930ee4dc  src/belege/web/sw.js
- blob:0fc42d68cda73da93fd671468a5df853370675e8  tests/notizen_stand.json
- blob:823c3a7edef18c2c91e50bb971b08d7377be4592  tests/test_anmeldeseite.py
- blob:ce9ef812464bb2370078dd57a7f76f8444ae82bb  tests/test_dienst.py
- blob:a9f7f2a401e38e1829362034172f71a7f571cea9  tests/test_geraetelog.py
- blob:3963fac3195800ee92602682f6345a9f4ec422b4  tests/test_notizen.py
- blob:b0fa721cf2538aba461ee9d35a94304e01a35979  tests/test_oberflaeche.py
- blob:b8d638f26a40a2d58ba4a40c4138bb5d7a5c4cb3  tests/test_spur.py
- fp:5a0b286131cd66f5d7ba06fb9e546445bd5d69a79a196f2b0397ed7d238b2b92  src/belege/dienst.py
- fp:147f242d65c7f9c42931ffbd59f1c438826d40fffb2cf00858c87ffa9f7e3566  src/belege/geraetelog.py
- fp:7fbf114d96c171ac9b64331b7b7e3b9f82e1dae426a8eb66fc58e5795e6a09ff  src/belege/texte_de.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  src/belege/web/app.css
- fp:08ff09a6f7718de439012d6a9a78442799913d26dbde8a35398cc841aed55657  src/belege/web/app.js
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  src/belege/web/installieren.js
- fp:602a57fe01494143f49ab9964428fb340091d3680904e4e3b61bf2c6b0f777d0  src/belege/web/spur.js
- fp:dae9e9f9a478699299d9a625bf2b58bdddaaf23ca46a8fa600b0ee3caf973f40  src/belege/web/sw.js
- fp:2e025a67146718469b215940aa832e135845e44c00a481341c77db4254a8d57e  tests/notizen_stand.json
- fp:125b231c60eebc954699de9e3aa2623940ecd1fb4d85bf33cbf9da31d96d8fd3  tests/test_anmeldeseite.py
- fp:c05a615a4dcdfa8a74aa45ecf2211825afb9dc5ed1b626eab4eced7f68ca093b  tests/test_dienst.py
- fp:2faa28b97bc822da951059cdd93b9d23586e14a7329ba39d30082365484b8055  tests/test_geraetelog.py
- fp:0ffc43321096b051494876e017a8241774766c4f97c050d6c86443f668591898  tests/test_notizen.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  tests/test_oberflaeche.py
- fp:d382a935dd38cdd808a5c1cc184c1c754c718b6b4c69a57b5bd8a009cf72415e  tests/test_spur.py
