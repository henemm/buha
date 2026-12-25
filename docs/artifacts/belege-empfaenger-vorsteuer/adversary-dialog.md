# Adversary Dialog — belege-empfaenger-vorsteuer
Spec: docs/specs/fast/belege-empfaenger-vorsteuer.md
Datum: 2026-12-25 10:03

## Checkliste
- [x] **AC-1:** Rechnung über 595 € inkl. 19 % an eine Person ohne Nennung der Firma: unsicher, Grund „nicht auf die Firma ausgestellt“, kein Vorsteuerschlüssel.
- [x] **AC-2:** Steht der Firmenname nur in einer E-Mail-Adresse, gilt die Rechnung als nicht auf die Firma ausgestellt.
- [x] **AC-3:** Nennt der Beleg die Firma oder die USt-IdNr. des Kunden, bleibt der Vorschlag unverändert.
- [x] **AC-4:** Bis 250 € brutto (Kleinbetragsrechnung) bleibt der Vorschlag unverändert, auch ohne Firmennamen.
- [x] **AC-5:** Auch eine gelernte Regel oder ein bekannter Aussteller macht einen solchen Beleg nicht sicher.
- [x] **AC-6:** Ohne Firmenname in der Konfiguration oder ohne lesbaren Text ändert sich nichts am Vorschlag.

## Dialog

### Runde 1
**Adversary:** Je AC ein Beweis (Test plus eigene Probe mit erfundenen Daten). AC-1 (595, 250,01, 7 %, 19+7 %), AC-2 (zehn Adressformen), AC-4 (250,00 und -250,00), AC-5 (bekannter Aussteller bleibt unsicher), AC-6 (Name oder Text leer, Brutto fehlt) belegt. F001 (MEDIUM, AC-3): „Co.KG“ wird als Web-Adresse gestrichen. F002 (LOW, AC-3): „&amp;“ in XML-Rechnungen verhindert den Treffer. F003 (LOW): wirksam nur mit mandantenname in der Konfiguration. Voller Testlauf 1895 grün. Verdict Runde 1: BROKEN.
**Implementierer:** F001 und F002 behoben, je zuerst roter Test. F003 wird beim Ausliefern geprüft.

### Runde 2
**Adversary:** Gegenproben zu F001, F002, AC-2 (14 Adressformen) und Laufzeit (bis 240.000 Zeichen, höchstens 0,06 s): behoben. Alle Aufrufer von schlage_vor reichen den Firmennamen durch. F004 (LOW): überlanger Zeichencode wirft ValueError. Verdict: VERIFIED.
**Implementierer:** F004 behoben (Länge begrenzt, Test vorher rot); gezielter Lauf 483 grün.

## Belege je Datei
Code reference: src/belege/kontierung.py:284
Code reference: src/belege/kontierung.py:304
Code reference: src/belege/kontierung.py:338
Code reference: src/belege/cli.py:251
Code reference: src/belege/config.py:121
Code reference: src/belege/texte_de.py:478
Code reference: werkzeuge/gesamt_schritte.py:100
Code reference: werkzeuge/kontierung_messen.py:41

## Herkunft der Vorbedingungen

| Feld | Produktions-Schreibstellen | Bedingung davor | Test für diesen Weg |
|---|---|---|---|
| DatevKonfig.firma | config.py:121 | [datev] mandantenname steht in config.toml | test_cli.py::test_65_*, test_gesamt_messen.py::test_65_*, test_kontierung_messen.py::test_65_* |
| Angaben.brutto | auslesen.py:144, auslesen.py:288 | lesbare E-Rechnung oder PDF mit erkanntem Betrag | test_cli.py::test_65_* (PDF) |
| Belegtext | cli.py:251, cli.py:276 | Beleg im Zeitraum | test_cli.py::test_65_kontieren_kennt_den_firmennamen |

## Verdict: VERIFIED

## Geprüfte Dateien

- sha256:caef72ae3fc5c2ddc7323a29a5f409767db8bdce89b03add2b0e03769dab04f1  src/belege/cli.py
- sha256:e63cb4ecb31da13242ccdc34e499700675869094083f8def47020b5d029f7ec6  src/belege/config.py
- sha256:9f891c85fe74d85f7e8d3dd53ae295e997839f6a18ad28070d32f270ddf4e019  src/belege/kontierung.py
- sha256:c4b711557fb1e6a51b28c1871b5bb26f289b1c039ebad907cc61609d7d39e299  src/belege/texte_de.py
- sha256:7c0b1acf07f4f165421bf506132d3c5a684a21d09fecd059301a93d89717e5bd  werkzeuge/gesamt_schritte.py
- sha256:2e147bd5d4f275d526946e91043e0eb3b02a71d2215e6fa98ae5e2c86387aa77  werkzeuge/kontierung_messen.py

## Prüfbasis

- base: 7d3a63615d700f89e910f2d503ee4401a0525e06
- blob:8c963dbf219a4c576c746a69cff5523e669d334c  src/belege/cli.py
- blob:947857ba5b25cc655021d5ec8900d102a758703a  src/belege/config.py
- blob:118b20dee194571c8147fdf8aee837746120127e  src/belege/kontierung.py
- blob:5636b4743b9f9b3fda5ebf70119a6b7776b4cacf  src/belege/texte_de.py
- blob:c7457f4f3c729651eb6bd41922245e8e0b0797c4  werkzeuge/gesamt_schritte.py
- blob:d5df47acfa67e59e79ba9d6ea0aa1873565937d9  werkzeuge/kontierung_messen.py
- fp:84d191ad8c928bd72181065a1023d8ef672b85cbf9adcd3410f43a39480ca620  src/belege/cli.py
- fp:bcc4372fed66f845be340c5ce43a16aa73f2b95c8882e2b3d78a9640bd8f473b  src/belege/config.py
- fp:cd744aedb7078c37f83581d34285a5a1655370ab6337d95ab2fd37dff5f45358  src/belege/kontierung.py
- fp:978015bef13c1b6f1303391cd87e268494c821b91a1da8fed1af1c68c99cf049  src/belege/texte_de.py
- fp:6447410c870059057387a3b0dffae1725a77f744dddaf178cf40438f4fa73703  werkzeuge/gesamt_schritte.py
- fp:2c249dd5da2a9151cdbf0b336f58b8df8c125ed4fc9d43ec590e44b2610d4534  werkzeuge/kontierung_messen.py
