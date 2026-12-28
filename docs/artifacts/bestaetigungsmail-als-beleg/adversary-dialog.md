# Adversary Dialog — bestaetigungsmail-als-beleg
Spec: docs/specs/fast/bestaetigungsmail-als-beleg.md
Datum: 2026-12-28 13:43

## Checkliste
- [x] **AC-1:** Given eine erfundene Bestätigungsmail ohne Belegwort im Betreff mit „Order Number“ und „Transaction ID“, deren Wert jeweils auf der Folgezeile steht / Then findet `BESTELLNUMMER` beide Nummern; `MAIL_NUMMER` und das Urteil von `beurteile_mail` bleiben unverändert („keine Rechnung im Mailtext“). — Beleg: 224 passed
- [x] **AC-2:** Given eine offene Zahlung über 12,34 € an „Domain Beispiel Ltd“ (erfunden), der Absender vom Betreiber als Belegquelle genannt (`belegquelle` art `hinzu`) und die Bestätigungsmail mit Endbetrag 12,34 EUR / When die Nachsuche läuft / Then wird die Mail mit Grund „Bestätigung einer genannten Belegquelle“ archiviert. — Beleg: 224 passed
- [x] **AC-3:** Given dieselbe Mail mit Endbetrag in USD, dessen EZB-Betrag am Belegtag innerhalb von 5 % der Zahlung liegt / Then wird sie archiviert; liegt er außerhalb oder fehlt der Kurs, nicht. — Beleg: 224 passed
- [x] **AC-4:** Given jeweils genau eine Abweichung: Absender nur gelernt statt genannt, keine Bestell- oder Transaktionsnummer, Betrag um einen Cent anders, privat bezahlt, anderer Rechnungsempfänger, Nummer schon als Rechnung bekannt / Then wird die Mail nicht archiviert und das Urteil bleibt das bisherige. — Beleg: 224 passed
- [x] **AC-5:** Given `gmail.importiere` ohne Prüfung `bestaetigung` (normaler Lauf `belege gmail`) / Then wird dieselbe Mail wie bisher nicht aufgenommen. — Beleg: 224 passed
- [x] **AC-6:** Given ein Zustand, in dem die Zahlung schon als durchsucht steht, ohne oder mit älterem Erkennungsstand, und der Zahltag liegt mehr als `VOR + 1` Tage zurück / When die Nachsuche läuft / Then wird die Zahlung erneut durchsucht und danach ist `ERKENNUNG` gespeichert; ein zweiter Lauf mit gleichem Stand durchsucht sie nicht mehr. Im Probelauf und bei gescheitertem Lauf wird der Stand nicht gespeichert. — Beleg: 224 passed
- [ ] **AC-7 (nachgelagert):** Given ausgeliefert / When der Morgenlauf auf dem Server gelaufen ist (oder vorgezogen) / Then ist die betroffene Zahlung aus #347 Fall 2 gedeckt, am Server nur lesend geprüft; ins Issue kommt nur „gedeckt ja/nein“, keine echten Daten. Beleg per `workflow.py nachweis`. — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Testlauf und Angriff auf F001 (PER_LINK nur lockerbar ohne gelieferte Datei) und F002 (BESTELLNUMMER). Ich fordere: gezielte Tests grün, eigene Regex-Probe mit erfundenen Texten, Prüfung der Linkfälle (mehrere Links, erster ohne Daten, zweiter Nicht-Beleg-Datei, ohne linkabruf), AC-5 ohne Prüfung.
**Implementierer:** `.venv/bin/pytest -q tests/test_erkennung.py tests/test_nachsuche.py tests/test_gmail.py` ergibt 224 passed. Regex-Probe: "Order Note5" trifft nicht, "Order No.: 123" und "Bestell-Nr. AB-12" treffen, "Order Numbers 12" trifft nicht, Wert auf Folgezeile nach Leerzeile wird gefunden. Linkfälle: test_350_f001_link_datei_ohne_beleg_wird_nicht_zur_bestaetigung (beide Parametrisierungen) und test_350_f001_linkabruf_ohne_datei_bleibt_lockerbar. Ohne `bestaetigung` bleibt das Verhalten wie bisher (AC-5-Test: Grund "keine Rechnung im Mailtext").
Code reference: src/belege/eingang/gmail.py:341-355
Code reference: src/belege/erkennung.py:339

### Runde 2
**Adversary:** Zweite Runde: AC-6, Probelauf, gescheiterter Lauf, Protokoll, unlockerbare Gründe, AC-2 bis AC-4, ADR-0022 außerhalb der Nachsuche. Wo kann sie noch brechen? Gemeinsames Bekannt über Zahlungen in cli; Massenmail ohne Belegwort.
**Implementierer:** AC-6: cmd_nachsuchen setzt durchsucht = {} bei abweichendem Stand und speichert ERKENNUNG nur nach gelungenem, nicht-trockenem Lauf (test_350_ac6_neuer_erkennungsstand_durchsucht_einmal_neu, ..._probelauf_und_gescheiterter_lauf_speichern_den_stand_nicht). LOCKERBAR enthält nur OHNE_RECHNUNG, OHNE_BELEGWORT, OHNE_ANGABEN, PER_LINK; privat, schon PDF, fremder Empfänger, Massenmail und Werbung mit Belegwort bleiben ausgeschlossen (test_350_ac4_pruefung_lockert_nur_lockerbare_gruende, test_350_gruende_als_konstanten_im_alten_wortlaut). Gemeinsames Bekannt über Zahlungen ist unschädlich: bei bestand=None erzeugte importiere bisher ohnehin je Aufruf ein eigenes, jetzt eines je Lauf; Verhalten bei vorhandenem Bestand unverändert. Massenmail ohne Belegwort trägt OHNE_RECHNUNG und ist laut Spec lockerbar. Protokoll: test_350_ac11_protokoll_nur_zahlen. ADR-0022 hat den Nachtrag #350; normaler Lauf übergibt keine Prüfung (Default None). AC-7 ist nachgelagert am Server und bleibt offen.
Code reference: src/belege/cli.py:162-178
Code reference: src/belege/eingang/nachsuche.py:88-118

### Runde 3
**Adversary:** Abdeckung der geänderten Dateien.
**Implementierer:** Alle vier Dateien belegt.
Code reference: src/belege/cli.py:162
Code reference: src/belege/eingang/gmail.py:341
Code reference: src/belege/eingang/nachsuche.py:88
Code reference: src/belege/erkennung.py:339

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

224 Tests grün, F001 und F002 behoben und eigens geprobt, AC-1 bis AC-6 belegt, AC-7 nachgelagert offen.

## Geprüfte Dateien

- sha256:dc3ad933dd939d7d145411eaad95521ddf0c161833434c7704ab0fce1b9da755  src/belege/cli.py
- sha256:713840d254cf3afc27081b6b278780d8799cc61814454e3262d2efa2c3d0ee85  src/belege/eingang/gmail.py
- sha256:312b25d157628619d81e24425f9773009230bf97672a12651d9e89b9c396adf9  src/belege/eingang/nachsuche.py
- sha256:ab31d08a229a68f902154869494505f2b7fcdb4db12cccb7b929a8836a304fbf  src/belege/erkennung.py

## Prüfbasis

- base: 741b6867936a7f0b09c244ca9ae4d1ec9180f9a4
- blob:7c978c90c88285e1d85eff11527e5afaaa05b326  src/belege/cli.py
- blob:94ab15d9b08b5feaeda4db2f666ad08801a46c33  src/belege/eingang/gmail.py
- blob:6de8633317e6dfabf085baa4ea3a1689de5b2188  src/belege/eingang/nachsuche.py
- blob:1289449c2f892b7b2807b2697e68111bdc747677  src/belege/erkennung.py
- fp:778096e7b011a848ed850c0d0261ca9c317023a975e36278aab61f7ac7e6be26  src/belege/cli.py
- fp:def0e5bc585b3e14a5d70db2802462663eed656ffe449a6667b9c507c055f449  src/belege/eingang/gmail.py
- fp:f9b73316914582f421fc1feb4ab9b014ff14af203790c911599687f09160576f  src/belege/eingang/nachsuche.py
- fp:2c1944d8cb4a084b5de03a491ddd4e41438c3c2334031e1e7a0158192de88e3d  src/belege/erkennung.py
