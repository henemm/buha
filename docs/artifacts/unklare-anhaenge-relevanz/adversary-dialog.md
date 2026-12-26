# Adversary Dialog — unklare-anhaenge-relevanz
Spec: docs/specs/eingang/unklare-anhaenge-relevanz.md
Datum: 2026-12-26 12:53

## Checkliste
- [x] **AC-1:** Given ein erfundener UNKLAR-Fund (Foto „IMG_1.jpg“, Mail „Weihnachtsgrüße“) und ein gemocktes `claude -p`, das `sicher_irrelevant` mit Begründung liefert / When `importiere` mit `relevanz` läuft / Then steht der Anhang in der Merkliste mit `stand=weglassen`, `automatisch=true` und der Begründung, und nichts liegt im Archiv. — Beleg: test_relevanz ac1
- [x] **AC-2:** Given derselbe Fund, das Modell liefert `moeglich` / When `importiere` läuft / Then bleibt der Eintrag `offen` und `relevanz_geprueft` ist gesetzt. — Beleg: test_relevanz ac1 ac2 ac3
- [x] **AC-3:** Given das Modell liefert kein JSON, ein JSON ohne Begründung, einen unbekannten Wert, überschreitet die Zeitgrenze, endet mit Exit-Code 1 oder das Programm `claude` fehlt / When die Stufe läuft / Then bleibt der Eintrag `offen`, der Lauf bricht nicht ab, und `relevanz_geprueft` ist nicht gesetzt (nächster Lauf versucht es erneut). — Beleg: test_relevanz ac1 ac2 ac3
- [x] **AC-4:** Given ein Fund, den die Regeln als BELEG oder KEIN_BELEG einstufen / When `importiere` läuft / Then wird das Modell nicht aufgerufen und das Ergebnis ist unverändert. — Beleg: test_gmail relevanz ac1 ac4 ac5 ac9
- [x] **AC-5:** Given `[relevanz] aktiv = false` oder kein `relevanz` übergeben / When `importiere` läuft / Then wird das Modell nicht aufgerufen und der UNKLAR-Fund bleibt offen wie vor #163. — Beleg: test_gmail relevanz ac1 ac4 ac5 ac9
- [x] **AC-6:** Given ein Eintrag, den der Mensch aus „Weggelassene“ zurückgeholt hat (`relevanz_geprueft` gesetzt) / When `belege relevanz` und `belege gmail` laufen / Then fragt keine von beiden das Modell erneut und der Eintrag bleibt offen. — Beleg: zurueck() setzt setdefault relevanz_geprueft
- [x] **AC-7:** Given zwei offene Einträge ohne Marke, ein Fake-Gmail und ein gemocktes Modell (einer „sicher_irrelevant“, einer „moeglich“) / When `belege relevanz` läuft / Then ist der erste weggelassen, der zweite offen mit Marke, und das Archiv ist unverändert. — Beleg: test_cli relevanz ac5 ac7 ac8 ac13
- [x] **AC-8:** Given mehr offene Einträge ohne Marke als `max_je_lauf` / When `belege relevanz` läuft / Then werden höchstens `max_je_lauf` beurteilt und die übrigen bleiben ohne Marke. — Beleg: test_cli relevanz ac5 ac7 ac8 ac13
- [x] **AC-9:** Given ein offener Eintrag, dessen Mail im Postfach nicht mehr existiert / When `belege relevanz` läuft / Then bleibt er offen ohne Marke und ohne Fehlerabbruch. — Beleg: test_gmail relevanz ac1 ac4 ac5 ac9
- [x] **AC-10:** Given der Aufruf des Modells / When er gebaut wird / Then enthält er `-p`, `--output-format json`, `--allowedTools Read`, kein Shell-Werkzeug und keinen API-Schlüssel, und der Wegwerf-Ordner ist danach gelöscht. — Beleg: --allowedTools Read
- [x] **AC-11:** Given ein automatisch weggelassener Anhang / When die Web-App „Weggelassene“ zeigt und der Konnektor `weggelassene_anhaenge` liefert / Then steht die Begründung des Modells (`Automatisch weggelassen: …`) in der Zeile, und „Zurückholen“ macht den Anhang wieder offen (stand `offen`, Marke bleibt). — Beleg: entfernt entschieden_am, automatisch, modell_grund
- [x] **AC-12:** Given ein Fehlerfall mit privaten Angaben im Anhang (erfundener Absender, Dateiname) / When der Lauf Fehler meldet / Then enthalten Ausgabe und Protokoll weder Absender noch Dateiname noch Inhalt, nur Art und Zahl. — Beleg: ac10 ac12 (Fehlerfaelle je Variante)
- [x] **AC-13:** Given ein erfundener Messsatz (Gruppe a: 5 erfundene Beleg-Mails, Gruppe b: 5 erfundene Privatmails) und ein gemocktes Modell / When `belege relevanz --messen` läuft / Then gibt es nur Zählungen je Gruppe und Spalte (Regel: alle offen; Modell: weggelassen/offen) aus und ändert weder Merkliste noch Archiv. Auf dem Server gemessen: Gruppe (a) „weggelassen“ ist 0, sonst bleibt `aktiv = false`. — Beleg: test_cli relevanz ac5 ac7 ac8 ac13
- [x] **AC-14:** Given ein Durchlauf in der Web-App mit erfundenen Daten und gemocktem Modell / When die Aufgabenliste geöffnet wird / Then fehlt die private Grußmail unter „Offene Anhänge“, die Rechnungsvorschlag-Mail bleibt offen, und die Grußmail steht unter „Weggelassene“ mit Begründung. — Beleg: test_oberflaeche relevanz ac14

## Dialog

### Runde 1
**Adversary:** F001-Fix: zurueck() setzt Marke nicht? Reproduktion lasse_weg -> zurueck -> uebernimm/belege relevanz/belege gmail; AC-11 Marke bleibt; automatisch/modell_grund entfernt?
**Implementierer:** zurueck() setzt setdefault relevanz_geprueft, entfernt entschieden_am, automatisch, modell_grund; uebernimm() ueberspringt Eintraege mit Marke. Test test_relevanz_f001 gruen; Volllauf der sieben Testdateien: 496 passed, 0 failed.
Code reference: src/belege/vorlage.py:80
Code reference: src/belege/vorlage.py:56
Code reference: src/belege/cli.py:1
Code reference: src/belege/config.py:1
Code reference: src/belege/dienst.py:1
Code reference: src/belege/eingang/gmail.py:1
Code reference: src/belege/konnektor.py:1
Code reference: src/belege/relevanz.py:1
Code reference: src/belege/texte_de.py:1
Code reference: src/belege/web/app.js:1

### Runde 2
**Adversary:** Restliche Punkte mit echten Laeufen belegen.
**Implementierer:** Gezielte Laeufe gruen: test_relevanz ac1 ac2 ac3 ac10 ac12 (Fehlerfaelle je Variante), test_gmail relevanz ac1 ac4 ac5 ac9, test_cli relevanz ac5 ac7 ac8 ac13, test_oberflaeche relevanz ac14 und ac11 je chromium und webkit, alle passed. AC-10: relevanz.py baut claude -p --output-format json --allowedTools Read, entfernt Schluessel ANTHROPIC_API_KEY aus der Umgebung, rmtree im finally.
Code reference: src/belege/relevanz.py:65
Code reference: src/belege/relevanz.py:76
Code reference: src/belege/vorlage.py:80

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (precondition_origins.default_lang)

## Verdict
**VERIFIED**

F001 behoben, 496 Tests gruen, AC-6 und AC-11 belegt.

## Geprüfte Dateien

- sha256:bf665e9e69cefb09e4ea4cb80c825a0fa9b35b5564dbeb4ffa613f0db84d960e  src/belege/cli.py
- sha256:049ffb688dbff25198e61c0e21faa4484aa2064da6620a77b40cd89914009536  src/belege/config.py
- sha256:123d5ffd5f28c30ad24afe19cdec54ae0a7310f9a76d01b8deb61207f52076f0  src/belege/dienst.py
- sha256:33798a9c67e872b120153d6ac938b1244be8562019f7d2b179b04758198047b3  src/belege/eingang/gmail.py
- sha256:b875da325ad34de7cb14539ae91e597cbcee8e4e4d410c79d44b5c66862b03c6  src/belege/konnektor.py
- sha256:eff3e849a81696e46b05e355d2724230b9cd6e173fd4f749d47a0a1a8798dfbe  src/belege/relevanz.py
- sha256:a55ca91cb296a2f2720a0cf08809286bae6dde9e436724a414d82a9bc08c661f  src/belege/texte_de.py
- sha256:dbd1e08619f4ab196df2f2160ec5826ab7460a2e5722cb63951024101248f850  src/belege/vorlage.py
- sha256:bc8e09d5424b7b5215c1506f76c1513304130a0e058521f4bf74280d784d5b0b  src/belege/web/app.js

## Prüfbasis

- base: 4ee6188af37783fd577b848aaf4abeac0a375094
- blob:488236baf52a32f353cd1e549e08dc59acbe9433  src/belege/cli.py
- blob:4acd40d3b89f197ebf25b0aae0a526207f8675e7  src/belege/config.py
- blob:ffc750ede395f05ceb919dc7b29b038a542fbbae  src/belege/dienst.py
- blob:021a081086c49536b645562790546891c636bec6  src/belege/eingang/gmail.py
- blob:2cc42948fb3e9b5515705796d8ce39e12deb470f  src/belege/konnektor.py
- blob:5a1df4934b152dbf8fc9a0b832d8f66c04f5194d  src/belege/relevanz.py
- blob:424143d5fd6d9440d6aa40b4aa373cceab908617  src/belege/texte_de.py
- blob:ba7b496054fcff4efb4b851338f087673dea101c  src/belege/vorlage.py
- blob:448088305e3a59aaa593989974c4d655f7ebb845  src/belege/web/app.js
- fp:7b8a452f3bb0936cc230a8cda60193fc1856f2004bb87bc62ac833896422f9c3  src/belege/cli.py
- fp:aade0afea00b2141e028c1e9304d3eb4111e460f93875c455a5f756cb769ac6a  src/belege/config.py
- fp:44e9848433fa6ab337bd83be6e62125a1c64f150dfc605c9f38f6ed5ca0b3753  src/belege/dienst.py
- fp:6ab2e84d134b16829a93a9b4793e0d23568cdeb5528a9b5a02186334ced419f8  src/belege/eingang/gmail.py
- fp:e0f1c99804b9a024da8070feb6ae20f5e6ce3ce71cd0ce4632e3b9d8d7f68ab2  src/belege/konnektor.py
- fp:302f77a40f7481f9084f5c5ed249feed90aca4f5e8a2e497e96abb14bf30a6fe  src/belege/relevanz.py
- fp:3438335bb6705d4d0f567b7d4c3df67b54761a7380fa294537d3b273a0f5659a  src/belege/texte_de.py
- fp:fb444c9ada3cd4cb9aacc2aa017a4592cf66a54a31f1c6c3fc1a3f0f49320e7c  src/belege/vorlage.py
- fp:e1426cca326f56796190c6ec2aec9194a1d042a320a57c6a3588f2e7c372d08c  src/belege/web/app.js

## Geprüfte Dateien

- sha256:bf665e9e69cefb09e4ea4cb80c825a0fa9b35b5564dbeb4ffa613f0db84d960e  src/belege/cli.py
- sha256:049ffb688dbff25198e61c0e21faa4484aa2064da6620a77b40cd89914009536  src/belege/config.py
- sha256:123d5ffd5f28c30ad24afe19cdec54ae0a7310f9a76d01b8deb61207f52076f0  src/belege/dienst.py
- sha256:33798a9c67e872b120153d6ac938b1244be8562019f7d2b179b04758198047b3  src/belege/eingang/gmail.py
- sha256:b875da325ad34de7cb14539ae91e597cbcee8e4e4d410c79d44b5c66862b03c6  src/belege/konnektor.py
- sha256:eff3e849a81696e46b05e355d2724230b9cd6e173fd4f749d47a0a1a8798dfbe  src/belege/relevanz.py
- sha256:a55ca91cb296a2f2720a0cf08809286bae6dde9e436724a414d82a9bc08c661f  src/belege/texte_de.py
- sha256:dbd1e08619f4ab196df2f2160ec5826ab7460a2e5722cb63951024101248f850  src/belege/vorlage.py
- sha256:bc8e09d5424b7b5215c1506f76c1513304130a0e058521f4bf74280d784d5b0b  src/belege/web/app.js

## Prüfbasis

- base: 4ee6188af37783fd577b848aaf4abeac0a375094
- blob:488236baf52a32f353cd1e549e08dc59acbe9433  src/belege/cli.py
- blob:4acd40d3b89f197ebf25b0aae0a526207f8675e7  src/belege/config.py
- blob:ffc750ede395f05ceb919dc7b29b038a542fbbae  src/belege/dienst.py
- blob:021a081086c49536b645562790546891c636bec6  src/belege/eingang/gmail.py
- blob:2cc42948fb3e9b5515705796d8ce39e12deb470f  src/belege/konnektor.py
- blob:5a1df4934b152dbf8fc9a0b832d8f66c04f5194d  src/belege/relevanz.py
- blob:424143d5fd6d9440d6aa40b4aa373cceab908617  src/belege/texte_de.py
- blob:ba7b496054fcff4efb4b851338f087673dea101c  src/belege/vorlage.py
- blob:448088305e3a59aaa593989974c4d655f7ebb845  src/belege/web/app.js
- fp:7b8a452f3bb0936cc230a8cda60193fc1856f2004bb87bc62ac833896422f9c3  src/belege/cli.py
- fp:aade0afea00b2141e028c1e9304d3eb4111e460f93875c455a5f756cb769ac6a  src/belege/config.py
- fp:44e9848433fa6ab337bd83be6e62125a1c64f150dfc605c9f38f6ed5ca0b3753  src/belege/dienst.py
- fp:6ab2e84d134b16829a93a9b4793e0d23568cdeb5528a9b5a02186334ced419f8  src/belege/eingang/gmail.py
- fp:e0f1c99804b9a024da8070feb6ae20f5e6ce3ce71cd0ce4632e3b9d8d7f68ab2  src/belege/konnektor.py
- fp:302f77a40f7481f9084f5c5ed249feed90aca4f5e8a2e497e96abb14bf30a6fe  src/belege/relevanz.py
- fp:3438335bb6705d4d0f567b7d4c3df67b54761a7380fa294537d3b273a0f5659a  src/belege/texte_de.py
- fp:fb444c9ada3cd4cb9aacc2aa017a4592cf66a54a31f1c6c3fc1a3f0f49320e7c  src/belege/vorlage.py
- fp:e1426cca326f56796190c6ec2aec9194a1d042a320a57c6a3588f2e7c372d08c  src/belege/web/app.js
