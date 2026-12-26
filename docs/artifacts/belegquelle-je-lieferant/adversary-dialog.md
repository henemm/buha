# Adversary Dialog — belegquelle-je-lieferant
Spec: docs/specs/fast/belegquelle-je-lieferant.md
Datum: 2026-12-26 20:07

## Checkliste
- [x] **AC-1:** Given eine offene Zahlung mit Gegenpartei / When „Kein Beleg nötig“ mit `immer` gewählt wird / Then sind Einzeleintrag und Regel gespeichert und jede andere Zahlung derselben normierten Gegenpartei ohne zugeordneten Beleg fehlt in der Liste und im Zähler. — Beleg: gezielte Tests 53 bestanden
- [x] **AC-2:** Given eine Regel / When später eine neue Zahlung derselben Gegenpartei ohne Beleg im Bestand steht / Then erscheint sie nicht in der Aufgabenliste; Zahlungen anderer Gegenparteien bleiben unberührt. — Beleg: gezielte Tests 53 bestanden
- [x] **AC-3:** Given eine Regel und eine Zahlung dieser Gegenpartei mit zugeordnetem Beleg / When die Listen gelesen werden / Then bleibt die Zuordnung maßgeblich: die Zahlung steht nicht unter „Kein Beleg nötig“ der Übergabe. — Beleg: gezielte Tests 53 bestanden
- [x] **AC-4:** Given eine Regel / When die Quartalsübergabe die Zahlungen ohne Beleg liest (`lies_ohne_beleg`) / Then stehen alle von der Regel getroffenen Zahlungen des Zeitraums mit dem Grund der Regel darin, ohne Doppelung bei vorhandenem Einzeleintrag. — Beleg: gezielte Tests 53 bestanden
- [x] **AC-5:** Given eine Zahlung ohne Namen / When `immer` gesendet wird / Then antwortet der Server 400 `ohne-namen` und schreibt weder Einzeleintrag noch Regel; die Oberfläche zeigt das Kästchen für solche Zahlungen gar nicht. — Beleg: gezielte Tests 53 bestanden
- [x] **AC-6:** Given eine Regel / When „Aufheben“ (`/api/regeln/{schluessel}/aufheben`) gewählt wird / Then ist die Regel weg, ihre Zahlungen stehen wieder in der Liste, bestehende Einzeleinträge bleiben; unbekannter Schlüssel 404. — Beleg: gezielte Tests 53 bestanden
- [x] **AC-7:** Given `immer` bei „Rückgängig“ / When `zurueck` mit `immer` läuft / Then sind Einzeleintrag und Regel gelöscht; ohne `immer` bleibt die Regel. — Beleg: gezielte Tests 53 bestanden
- [x] **AC-8:** Given die Abnahme-Instanz (`nur_lesen`), fremde Herkunft oder fehlende Anmeldung / When einer der neuen Schreibwege oder `immer` genutzt wird / Then 403 bzw. 401 und nichts geschrieben. — Beleg: gezielte Tests 53 bestanden
- [x] **AC-9:** Given Regeln vorhanden / When die Aufgabenliste in der Web-App geöffnet wird (Desktop 1280 px und schmal 390 px) / Then steht die Gruppe „Regeln: Kein Beleg nötig“ mit Name, Grund, Datum und „Aufheben“ da, und das Kästchen im Zahlungskasten merkt eine neue Regel in einem Durchlauf mit Aufheben und Neuladen. — Beleg: gezielte Tests 53 bestanden
- [x] **AC-10:** Given eine alte Datenbank ohne Tabelle `ohne_beleg_regel` / When gelesen wird / Then verhält sich alles wie bisher, ohne dass eine Datei angelegt oder verändert wird. — Beleg: gezielte Tests 53 bestanden

## Dialog

### Runde 1
**Adversary:** F003: Jede anlegbare Regel muss aufhebbar sein. Die Pruefung len(normiert(name)) > 200 steht in kein_beleg vor dem Schreiben; das Aufheben-Muster erlaubt 1 bis 200 Zeichen ohne Leerraum, Schraegstrich, Steuerzeichen. Eszett, Ligaturen (ss, ffi 3x, Iota mit Tonos 3x) wachsen beim Grossschreiben: die Laenge wird an normiert() geprueft, also am gespeicherten Schluessel.
**Implementierer:** Fuzz ueber 30000 zufaellige Namen aus Wachstumszeichen, Leerraum, Schraegstrich, Steuerzeichen: kein normierter Schluessel bis 200 Zeichen, den das Muster ablehnt (0 Treffer). Gezielter Test ueber den echten Dienst (ss x100, ffi x66, Iota-Tonos x66, n-Apostroph x100, 200 A, 200 Ae, 4-Byte-Zeichen x200, CJK x200, Grenze +1 jeweils): bis 200 Zeichen 200 und Aufheben 200, danach Regeln leer; darueber 400 name-zu-lang und keine Regel.
Code reference: src/belege/zuordnung.py:655
TEXT 2>&1 | tail -n 8

### Runde 2
**Adversary:** URL-Zeilenlimit von aiohttp bei Schluessel nahe 200 Zeichen mit URL-Kodierung.
**Implementierer:** Schlechtester Fall 200 Zeichen x 12 Byte (4-Byte-UTF-8 kodiert als %XX) = ca. 2400 Zeichen, unter dem Limit 8190; der Test mit 200 Zeichen ausserhalb der BMP und CJK lief durch (Aufheben 200). Regressionen: Gezielte Tests -k 155 53 bestanden, tests/test_dienst.py und tests/test_zuordnung.py 493 bestanden. Rest-Hinweis LOW: app.js:541 kennt name-zu-lang nicht eigens (allgemeiner Fehlertext), Regeln aus Altbestand ueber 200 gibt es laut Aufgabe nicht, da Funktion unveroeffentlicht.
Code reference: src/belege/dienst.py:789
Code reference: src/belege/dienst.py:770
Code reference: src/belege/web/app.js:541
Code reference: src/belege/texte_de.py:165
TEXT 2>&1 | tail -n 8

### Runde 3
**Adversary:** Belege je Punkt, AC-1 bis AC-10 ohne Regression.
**Implementierer:** Beleg AC-1 bis AC-10: gezielte Tests 53 bestanden
Code reference: src/belege/zuordnung.py:661
TEXT 2>&1 | tail -n 8

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Kein Sprachprofil konfiguriert (precondition_origins.default_lang). Schluessel entsteht nur in zuordnung.py:661 aus normiert(name); Bedingung davor: immer gesetzt, Name nicht leer und normiert hoechstens 200 Zeichen (zuordnung.py:653-656); Test fuer diesen Weg: test_155_ac6_zu_langer_name_bekommt_keine_regel und test_155_ac6_grenzname_ist_anlegbar_und_aufhebbar.
TEXT 2>&1 | tail -n 8

## Verdict
**VERIFIED**

F003 und F004 behoben, kein Gegenbeweis in Fuzz, Dienst-Test, Grenzfaellen und URL-Limit; AC-1 bis AC-10 ohne Regression (gezielte Tests gruen).
TEXT 2>&1 | tail -n 8

## Geprüfte Dateien

- sha256:40642dd27dba3c034be2feb438e8111646560ef384f063412f24ba6b5f02f001  src/belege/dienst.py
- sha256:1ddbed970a885791b705d5780ed8d5c27fe2e163aacd5cbd59e82095ba559ca9  src/belege/texte_de.py
- sha256:7e25cb87eb685ddc09199ffefa50fdd9561314cc2d81944be597a79e97552ac5  src/belege/web/app.js
- sha256:67fda5cb1255034d7d0b02c4644fad811165720b9da81d1c916b0569f1480ea5  src/belege/zuordnung.py

## Prüfbasis

- base: 4ec974a193bd8785996a41d265f6b9f80264df76
- blob:9602c1de24821670e38fc2f2fc4535de9500ac2c  src/belege/dienst.py
- blob:f47a3e0b0f98c701826861d37c04a68347a7ebb8  src/belege/texte_de.py
- blob:40ca052c050d99230e87d156707b30a4d65bd37d  src/belege/web/app.js
- blob:83e25d35dcde2ebf2d7bd0c844ad04c8a18b72af  src/belege/zuordnung.py
- fp:8611d4410e4a8cdf84cdc0be57b28f276c9d1db521e97ec09d2f2171cd96e29d  src/belege/dienst.py
- fp:99fa2076bb23837e541639e700840e758bcdac6e1f20e13b86113613939013eb  src/belege/texte_de.py
- fp:73c26f0c5dd760c21fb57e589c13a6cff39ff9db89f3056fb80c5356f6a2ead9  src/belege/web/app.js
- fp:01a6938a39c03ed1aa828bb63b8d5e14312691386f0f41134d2ea3160c80e0f1  src/belege/zuordnung.py

## Geprüfte Dateien

- sha256:40642dd27dba3c034be2feb438e8111646560ef384f063412f24ba6b5f02f001  src/belege/dienst.py
- sha256:1ddbed970a885791b705d5780ed8d5c27fe2e163aacd5cbd59e82095ba559ca9  src/belege/texte_de.py
- sha256:7e25cb87eb685ddc09199ffefa50fdd9561314cc2d81944be597a79e97552ac5  src/belege/web/app.js
- sha256:67fda5cb1255034d7d0b02c4644fad811165720b9da81d1c916b0569f1480ea5  src/belege/zuordnung.py

## Prüfbasis

- base: 4ec974a193bd8785996a41d265f6b9f80264df76
- blob:9602c1de24821670e38fc2f2fc4535de9500ac2c  src/belege/dienst.py
- blob:f47a3e0b0f98c701826861d37c04a68347a7ebb8  src/belege/texte_de.py
- blob:40ca052c050d99230e87d156707b30a4d65bd37d  src/belege/web/app.js
- blob:83e25d35dcde2ebf2d7bd0c844ad04c8a18b72af  src/belege/zuordnung.py
- fp:8611d4410e4a8cdf84cdc0be57b28f276c9d1db521e97ec09d2f2171cd96e29d  src/belege/dienst.py
- fp:99fa2076bb23837e541639e700840e758bcdac6e1f20e13b86113613939013eb  src/belege/texte_de.py
- fp:73c26f0c5dd760c21fb57e589c13a6cff39ff9db89f3056fb80c5356f6a2ead9  src/belege/web/app.js
- fp:01a6938a39c03ed1aa828bb63b8d5e14312691386f0f41134d2ea3160c80e0f1  src/belege/zuordnung.py
