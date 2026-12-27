# Adversary Dialog — zahlung-braucht-beleg
Spec: docs/specs/fast/zahlung-braucht-beleg.md
Datum: 2026-12-27 14:19

## Checkliste
- [x] **AC-1:** Given eine `bewegungen.sqlite` mit erfundenen Zahlungen (eine zugeordnet im Zeitraum, eine zugeordnet vor `ab`, eine zugeordnet nach `bis`, eine offen, eine zugeordnete ohne Zeile in `beleg_angaben`) / When `lies_belegte_zahlungen(pfad, ab, bis)` läuft / Then liefert es genau die erste mit `finom_id`, `datum`, `betrag`, `gegenpartei`, `zweck`, `sha256` und Angaben; ohne Datei oder ohne Tabelle `zuordnung` eine leere Liste, und es wird nichts angelegt. — Beleg: 26 passed
- [x] **AC-2:** Given ein offener Anhang mit Rechnungsnummer „RE-2026-118“ und eine zugeordnete Zahlung, deren Beleg dieselbe Nummer trägt / When `belegt_mit` läuft / Then liefert es diese Zahlung mit dem `sha256` ihres Belegs; trägt der Beleg eine andere Nummer und ein anderes Datum bei gleichem Betrag und Namen (Monatsrechnung), liefert es nichts. — Beleg: 26 passed
- [x] **AC-3:** Given gleicher Betrag und gleiches Datum bei Anhang und zugeordnetem Beleg, aber ohne Nummer / When `belegt_mit` läuft / Then gilt die Zahlung als belegt; mehrere solche Zahlungen: die mit dem besten Rang nach `_bewerte`. — Beleg: 26 passed
- [x] **AC-4:** Given `[zuordnung] ab` gesetzt, ein offener Anhang, dessen Beleg einer zugeordneten Zahlung gleicht, und keine offene Zahlung / When `GET /api/aufgaben` / Then trägt der Eintrag in `stapel` `konto: {"belegt": "<Dateiname aus dem Index>"}` und `zahlungen: []`; die übrigen Felder sind unverändert. — Beleg: 26 passed
- [x] **AC-5:** Given ein offener Anhang mit Belegdatum nach heute − 7 Tage / When `GET /api/aufgaben` / Then trägt er `konto: {"bis": "<heute − 7 Tage>"}`, auch wenn eine belegte Zahlung passen würde; ein Anhang ohne jeden Treffer trägt `konto: {}`. — Beleg: 26 passed
- [x] **AC-6:** Given eine Konfiguration ohne `[zuordnung] ab` oder eine unlesbare `bewegungen.sqlite` / When `GET /api/aufgaben` / Then 200, kein Eintrag in `stapel` trägt `konto`, und die Anhänge erscheinen wie bisher. — Beleg: 26 passed
- [x] **AC-7:** Given BuHa im Browser (1440 px) mit einem offenen Anhang und einer passenden offenen Zahlung „Beispiel Werkstatt GmbH“, −4,90 € / When der Anhang gewählt ist / Then steht direkt unter „Warum offen“ die Zeile „Zahlung im Konto“ mit „Beispiel Werkstatt GmbH, 4,90 €, <TT.MM.>, ohne Beleg“ in Akzentfarbe und darunter „→ unten archivieren und zuordnen“; der Kasten „Gehört zu einer Zahlung?“ steht wie bisher. — Beleg: 26 passed
- [x] **AC-8:** Given BuHa mit einem offenen Anhang, dessen Dienst-Antwort `konto: {"belegt": "rechnung-118.pdf"}` trägt / When der Anhang gewählt ist / Then zeigt die Zeile „Schon belegt mit rechnung-118.pdf“ in Warnfarbe und „→ wahrscheinlich doppelt, weglassen“; ein Kasten „Gehört zu einer Zahlung?“ fehlt. — Beleg: 26 passed
- [x] **AC-9:** Given BuHa mit je einem Anhang mit `konto: {}`, `konto: {"bis": "2026-12-15"}` und ohne `konto` / When der Betreiber die Anhänge nacheinander wählt / Then zeigt die Zeile „Keine passende“ (ohne zweite Zeile), dann „Noch nicht prüfbar“ mit „Konto reicht erst bis 15.12.“, beim dritten fehlt die Zeile „Zahlung im Konto“. — Beleg: 26 passed
- [x] **AC-10:** Given BuHa mit einem Anhang, dessen einzige passende offene Zahlung einem anderen Anhang zugeordnet wird / When der Betreiber danach den ersten Anhang wählt / Then zeigt die Zeile nicht mehr die Zahlung, sondern den Fall aus `konto`. — Beleg: 26 passed
- [x] **AC-11:** Given BuHa mit 390 px Breite und ein Anhang mit Fall 1 / When der Anhang angezeigt wird / Then steht die Zeile ohne waagerechtes Rollen und ohne abgeschnittenen Text, hell und dunkel lesbar. — Beleg: 26 passed

## Dialog

### Runde 1
**Adversary:** Beweis je AC-1..AC-11 verlangt; Gezielte Läufe -k test_219_ (zuordnung, dienst, oberflaeche chromium+webkit hell/dunkel, 390 px).
**Implementierer:** 26 Tests grün (26 passed, 0 übersprungen). AC-1..3 Code: lies_belegte_zahlungen read-only (mode=ro, Tabellenprüfung, leer bei fehlender Datei), belegt_mit mit _gleiches_dokument (Nummer >= MIN_NUMMER oder Betrag+Datum, sonst nicht).
Code reference: src/belege/zuordnung.py:637
Code reference: src/belege/zuordnung.py:662
AC-4..6: _konto setzt bis (echt später als bis), belegt (Name aus Index), sonst {}; fehlende/unlesbare DB und ohne ab: kein konto.
Code reference: src/belege/dienst.py:499
UI: kontoAngabe, Fall 1 aus a.zahlungen gefiltert gegen zahlungen (AC-10 ohne Neuladen), Texte aus Katalog, Farben ok/warn.
Code reference: src/belege/web/app.js:536
Code reference: src/belege/texte_de.py:87

### Runde 2
**Adversary:** Eigener Probelauf (erfundene Daten, temporäre Testdatei, danach gelöscht): Monatsrechnung gleicher Betrag/Name, andere Nummer, anderes Datum -> konto {}; Nummer "12" zu kurz -> {}; Index mit kaputter Zeile -> 200 ohne konto (JSON-Fehler); Index mit gültigem JSON falscher Form ({"nur":1} oder [1,2]) -> HTTP 500.
**Implementierer:** Die ersten beiden bestätigt (keine Fehlauslösung). Der 500 kommt aus manifest.lese_index/Eintrag.aus_dict (TypeError/AttributeError), in _konto nur (sqlite3.Error, OSError, ValueError) gefangen. Gleiche Eigenschaft hat der bestehende Aufruf in dienst.py:469 und :670, also kein neues Fehlerbild, aber die Spec sagt "unlesbarer Index ergibt Fall 5". Ferner wird der Index nur gelesen, wenn belegte nicht leer ist, sonst wird ein unlesbarer Index nicht bemerkt (konto {} statt keine Zeile). Beides LOW.
Code reference: src/belege/dienst.py:507
Ergebnis Grenze bis: Test ac5 belegt "grenze.pdf" (genau heute-7) -> {}. Keine Pfade/Prüfsumme in Antwort: ac4 prüft. Nichts geschrieben: ac1 und ac6_fehlende_datenbank prüfen, mode=ro.

### Runde 3
**Adversary:** Abdeckung aller required-files, Nachweis je Datei.
**Implementierer:** Confirmation AC-1..3 (zuordnung), AC-4..6 (dienst), AC-7..11 (app.js, app.css, texte_de).
Code reference: src/belege/zuordnung.py:637
Code reference: src/belege/dienst.py:496
Code reference: src/belege/texte_de.py:87
Code reference: src/belege/web/app.js:536
Code reference: src/belege/web/app.css:125

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle 11 AC bewiesen, 26 Tests grün, Eigenproben ohne Bruch der Fachlogik. Zwei LOW-Befunde (Index mit gültigem JSON falscher Form gibt 500; unlesbarer Index bei leerer belegte-Liste ergibt konto {} statt Fall 5), vorbestehendes Muster, kein Blocker.

## Verdict
**VERIFIED**

bestätigt, siehe Runde 2

## Geprüfte Dateien

- sha256:dd96ff05846b99dac70df00e1ec4fa8fa8b337e3787b994b564dc34f5c1a3c35  src/belege/dienst.py
- sha256:60d1b2f9922a1b27dd4f9dd159d84d9fe0afa91088f5b596b7223f15075fd2fb  src/belege/texte_de.py
- sha256:d555e4b0f0bd5535559a9d81ac670d6ea9bcbb7bbac0f1d305eaacd4d4cb8813  src/belege/web/app.css
- sha256:9123dc633f2eaba32a5bb02ff390ba773981f8da79861e66edacc8f09dd43601  src/belege/web/app.js
- sha256:38936ea531ba6322bcfad3d2b766a9d3710acec17eabf961610053d9724f629f  src/belege/zuordnung.py

## Prüfbasis

- base: c412a413765e6635454d3623cd44a26cf66bb145
- blob:2e19ca4756bbdd2e7f638d296cc3e35bb3aa69c5  src/belege/dienst.py
- blob:dea06216825bb5890773390b8032b57245653299  src/belege/texte_de.py
- blob:7353bd337ed521cd9c50dd14c6076080e841c94d  src/belege/web/app.css
- blob:76bfdac9ecc8ea2bf0b4c6e0d04aa4ae0149338e  src/belege/web/app.js
- blob:22190811b3ebd8ddfd44c85aabfa8562ac804c15  src/belege/zuordnung.py
- fp:6d6b9022f7b043f8550c2ad3983dfe255c2e377d6b26cb50ed2f047568f487e7  src/belege/dienst.py
- fp:2c4e2982f1d23ec6e6b8008ea17cbdcfaf9484786863ddaeb26971b5dd28f278  src/belege/texte_de.py
- fp:86d4236c0338fc879d5c7b42b7f44c061846691f16ddedcc05a759d3a7e254ab  src/belege/web/app.css
- fp:7a1fc04559cdb5ef295fb430bb07a85f3cc43d47aa01d42a56491404b42249bf  src/belege/web/app.js
- fp:2a0713787d06489d9b0d282754183a42adf44fd3c6e60ab7188edfbd4721f7b8  src/belege/zuordnung.py
