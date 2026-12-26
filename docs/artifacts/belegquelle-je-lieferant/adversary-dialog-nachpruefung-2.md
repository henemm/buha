# Adversary Dialog — belegquelle-je-lieferant
Spec: docs/specs/fast/belegquelle-je-lieferant.md
Datum: 2026-12-26 19:58

## Checkliste
- [ ] **AC-1:** Given eine offene Zahlung mit Gegenpartei / When „Kein Beleg nötig“ mit `immer` gewählt wird / Then sind Einzeleintrag und Regel gespeichert und jede andere Zahlung derselben normierten Gegenpartei ohne zugeordneten Beleg fehlt in der Liste und im Zähler.
- [ ] **AC-2:** Given eine Regel / When später eine neue Zahlung derselben Gegenpartei ohne Beleg im Bestand steht / Then erscheint sie nicht in der Aufgabenliste; Zahlungen anderer Gegenparteien bleiben unberührt.
- [ ] **AC-3:** Given eine Regel und eine Zahlung dieser Gegenpartei mit zugeordnetem Beleg / When die Listen gelesen werden / Then bleibt die Zuordnung maßgeblich: die Zahlung steht nicht unter „Kein Beleg nötig“ der Übergabe.
- [ ] **AC-4:** Given eine Regel / When die Quartalsübergabe die Zahlungen ohne Beleg liest (`lies_ohne_beleg`) / Then stehen alle von der Regel getroffenen Zahlungen des Zeitraums mit dem Grund der Regel darin, ohne Doppelung bei vorhandenem Einzeleintrag.
- [ ] **AC-5:** Given eine Zahlung ohne Namen / When `immer` gesendet wird / Then antwortet der Server 400 `ohne-namen` und schreibt weder Einzeleintrag noch Regel; die Oberfläche zeigt das Kästchen für solche Zahlungen gar nicht.
- [ ] **AC-6:** Given eine Regel / When „Aufheben“ (`/api/regeln/{schluessel}/aufheben`) gewählt wird / Then ist die Regel weg, ihre Zahlungen stehen wieder in der Liste, bestehende Einzeleinträge bleiben; unbekannter Schlüssel 404.
- [ ] **AC-7:** Given `immer` bei „Rückgängig“ / When `zurueck` mit `immer` läuft / Then sind Einzeleintrag und Regel gelöscht; ohne `immer` bleibt die Regel.
- [ ] **AC-8:** Given die Abnahme-Instanz (`nur_lesen`), fremde Herkunft oder fehlende Anmeldung / When einer der neuen Schreibwege oder `immer` genutzt wird / Then 403 bzw. 401 und nichts geschrieben.
- [ ] **AC-9:** Given Regeln vorhanden / When die Aufgabenliste in der Web-App geöffnet wird (Desktop 1280 px und schmal 390 px) / Then steht die Gruppe „Regeln: Kein Beleg nötig“ mit Name, Grund, Datum und „Aufheben“ da, und das Kästchen im Zahlungskasten merkt eine neue Regel in einem Durchlauf mit Aufheben und Neuladen.
- [ ] **AC-10:** Given eine alte Datenbank ohne Tabelle `ohne_beleg_regel` / When gelesen wird / Then verhält sich alles wie bisher, ohne dass eine Datei angelegt oder verändert wird.

## Dialog

### Runde 1
**Adversary:** F002-Fix pruefen (Muster [^\s/\x00-\x1f]{1,1000}, dienst.py:789). Pruefe Kombinierende Marken, Pfadtricks, Punkt, lange Namen beim Anlegen.
**Implementierer:** tests/test_dienst.py + tests/test_zuordnung.py: 490 passed. Eigene Sonde (zahlungen_client, Schluessel urllib-quote-kodiert wie app.js:347): Bẖ/ΐ-Namen, Umlaute, Foo.Bar (Schluessel FOOBAR), a.b.c, Zero-Width-Space: alle aufheben 200. Pfadtricks %2e%2e, .., %2e, a%2Fb, a%5Cb, %00, a%0ab, %E2%80%8B, %252e: alle 404 (kein Pfadzugriff, SQL parametrisiert zuordnung.py:636).
Code reference: src/belege/dienst.py:789

### Runde 2
**Adversary:** Lange Namen: kein Laengenlimit beim Anlegen (zuordnung.py:652-659 schreibt normiert(name) unbegrenzt). Sonde: "A"*1000 -> anlegen 200, aufheben 200. "A"*1001 -> anlegen 200, Regel mit Schluessel 1001, aufheben 404. "A"*3000 und "x"*7000: 404. Eszett*600 (upper() verdoppelt, Schluessel 1200) und U+FB03*400 (Schluessel 1200): 404. CJK*300 (Schluessel 300): 200, CJK*1200: 400 (aiohttp-Zeilenlimit der URL, noch vor dem Handler). Die Regel ist angelegt und wirkt, laesst sich aber nicht aufheben; sie bleibt dauerhaft in der Liste ohne Ausweg.
**Implementierer:** keine Gegenbelege; das Muster begrenzt auf 1000, das Anlegen nicht. Realistische Bankname bis ca. 140 Zeichen, aber die Eingabe stammt aus Fremddaten (Gegenpartei der Bank). Spec Zeile 35 nennt 1-100 Buchstaben/Ziffern und ist veraltet (Spec-Klarstellung noetig, LOW).
Code reference: src/belege/zuordnung.py:652

### Runde 3
**Adversary:** UI-Weg und Texte: app.js kodiert mit encodeURIComponent (app.js:347); Text "Aufheben" unveraendert (texte_de.py:165). Die Langschluessel-Luecke trifft diesen Weg ebenso (URL-Zeilenlimit bei Nicht-ASCII ab ca. 400 Zeichen).
**Implementierer:** keine Aenderung dort.
Code reference: src/belege/web/app.js:347
Code reference: src/belege/texte_de.py:165
Code reference: src/belege/zuordnung.py:636
Code reference: src/belege/dienst.py:789

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Kein Sprachprofil konfiguriert (precondition_origins.default_lang). Schluessel entsteht in zuordnung.py:659 aus normiert(name); Bedingung davor: immer gesetzt und Zahlung neu eingetragen, Name nicht leer; Test fuer diesen Weg: test_155_ac6_regel_mit_umlaut_oder_langem_namen_ist_aufhebbar deckt Namen bis 135 Zeichen, fuer Schluessel ueber 1000: keiner (Finding F003).

## Verdict
**BROKEN**

Finding F003 MEDIUM edge_case: Regel mit normiertem Schluessel ueber 1000 Zeichen (oder ueber ca. 400 Nicht-ASCII-Zeichen wegen URL-Limit) laesst sich anlegen, aber nicht aufheben (404/400). Code reference: src/belege/dienst.py:789 und src/belege/zuordnung.py:659. Spec AC-6 verlangt Aufhebbarkeit jeder Regel. Abhilfe: Namenslaenge beim Anlegen begrenzen (z. B. 200 wie Dateiname) oder Schluessel auf Hash kuerzen/Aufheben per Body statt Pfad. Finding F004 LOW: Spec Zeile 35 (1-100 Buchstaben/Ziffern) widerspricht dem neuen Muster; Spec-Klarstellung noetig. F002 (kombinierende Marken) behoben.

## Geprüfte Dateien

- sha256:9c16088a9626f52c018e9315a07422aa64c1f4705f367141a8830c81dc8375b4  src/belege/dienst.py
- sha256:1ddbed970a885791b705d5780ed8d5c27fe2e163aacd5cbd59e82095ba559ca9  src/belege/texte_de.py
- sha256:7e25cb87eb685ddc09199ffefa50fdd9561314cc2d81944be597a79e97552ac5  src/belege/web/app.js
- sha256:3da67a6f7ea94e30da407a56f7c76501c38454d5be63973ceac74d116b3835b2  src/belege/zuordnung.py

## Prüfbasis

- base: 4ec974a193bd8785996a41d265f6b9f80264df76
- blob:7171a07eac840c60bd65052502f2bcd1e63d3bc3  src/belege/dienst.py
- blob:f47a3e0b0f98c701826861d37c04a68347a7ebb8  src/belege/texte_de.py
- blob:40ca052c050d99230e87d156707b30a4d65bd37d  src/belege/web/app.js
- blob:1fcfffd2cee124555350c6f3f6c77594a123040e  src/belege/zuordnung.py
- fp:5b9558d02a3ec6afc7114d5015665de1009de10100cafff40efb58eacbe19c4f  src/belege/dienst.py
- fp:99fa2076bb23837e541639e700840e758bcdac6e1f20e13b86113613939013eb  src/belege/texte_de.py
- fp:73c26f0c5dd760c21fb57e589c13a6cff39ff9db89f3056fb80c5356f6a2ead9  src/belege/web/app.js
- fp:abb133f5bf5b14ad3ad6c6e406c01fa98cb22c0d81f7854252b79e79242a8540  src/belege/zuordnung.py
