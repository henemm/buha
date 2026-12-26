# Adversary Dialog — datev-deckung
Spec: docs/specs/fast/datev-deckung.md
Datum: 2026-12-26 10:07

## Checkliste
- [x] **AC-1:** Given eine Zahlung ohne Archiv-Beleg und eine Bestandsdatei mit passendem Betrag, Datum und Gegenpartei / When `belege zuordnen` läuft / Then steht die Zahlung in `datev_deckung` und nicht mehr unter den offenen Zahlungen. — Beleg: Test test_156_ac1_ac2_ac6_zuordnen_mit_bestand_zweimal
- [x] **AC-2:** Given eine Zahlung hat einen Archiv-Beleg oder die Bestandsdatei passt nicht eindeutig / When `belege zuordnen` läuft / Then bleibt die Archiv-Zuordnung unverändert bzw. die Zahlung offen; es gibt keine Mehrfachzuordnung einer Bestandsdatei. — Beleg: zwei passende Bestandsdateien fuer eine Zahlung ergeben 0 Deckungen
- [x] **AC-3:** Given Zahlungen sind durch den Bestand gedeckt / When die Aufgabenliste (`/api/aufgaben`) und die Web-App geladen werden / Then zeigt sie die Zeile „n weitere liegen bei DATEV“ statt Zahlungen „ohne Beleg“; ohne Deckung erscheint die Zeile nicht und die Antwort bleibt wie bisher. — Beleg: dienst.aufgaben fuegt "datev" nur bei Zahl > 0 ein
- [x] **AC-4:** Given gedeckte Zahlungen / When die Übergabe ans Steuerbüro die offenen Zahlungen zählt / Then zählen gedeckte Zahlungen nicht als offen. — Beleg: zaehlen gedeckte nicht offen (test_156_ac4)
- [x] **AC-5:** Given der Bestandsordner ist nicht gesetzt / When `belege zuordnen` läuft / Then verhält sich alles wie bisher, ohne Fehler. — Beleg: Nicht gesetzt: test_156_ac5_ohne_bestand_wie_bisher
- [x] **AC-6:** Given ein Lauf mit Bestand / When er endet / Then ist im Archiv, im Index und im Bestandsordner nichts geändert, und ein zweiter Lauf erzeugt keine doppelten Einträge. — Beleg: zweiter Lauf "0 neu", Bestand-Hashes gleich
- [x] **AC-7:** Given der Durchlauf mit erfundenen Daten in der lokal gestarteten Web-App / When die Aufgabenliste geöffnet wird / Then ist die DATEV-Zeile sichtbar (Beleg per Bildschirmfoto mit erfundenen Daten). — Beleg: adversary-screenshot.png zeigt erfundene Daten

## Dialog

### Runde 1
**Adversary:** AC-1/AC-2/AC-6: Zahlung mit Bestandsdatei; zweiter Lauf; Archiv/Index/Bestand unveraendert; Mehrdeutigkeit.
**Implementierer:** Test test_156_ac1_ac2_ac6_zuordnen_mit_bestand_zweimal (tests/test_cli.py) prueft Deckung T4, Archiv-Paar T1 unveraendert, zweiter Lauf "0 neu", Bestand-Hashes gleich. Eigene Gegenprobe (erfundene Daten): zwei passende Bestandsdateien fuer eine Zahlung ergeben 0 Deckungen (mehrdeutig bleibt offen); ordne_datev_zu bildet nie ein Paar mit Archiv-Beleg; INSERT OR IGNORE plus PRIMARY KEY finom_id und UNIQUE sha256 verhindern Doppeleintraege (decke).
Code reference: src/belege/zuordnung.py:129
Code reference: src/belege/cli.py:124

### Runde 2
**Adversary:** AC-5: Bestandsordner nicht gesetzt, fehlend, unlesbar, kaputte Datei.
**Implementierer:** Nicht gesetzt: test_156_ac5_ohne_bestand_wie_bisher, keine Tabelle datev_deckung angelegt. Gegenproben: kaputte PDF und leere Datei im Bestand: Lauf 0, kein Absturz. Ordner fehlt: Exit 1, Meldung nur mit Fehlerart, KEIN Archiv-Paar gespeichert (zuordnung bleibt leer) - Abweichung zu "wie bisher" nur bei gesetztem, aber fehlendem Ordner (Spec nennt nur "nicht gesetzt"); passt zu belege lesen (erkennung.lies_bestand wirft ebenso). Unlesbare Datei (chmod 0): ebenfalls Exit 1, nichts gespeichert. Finding F001 LOW (Spec-Klarstellung noetig).
Code reference: src/belege/cli.py:125

### Runde 3
**Adversary:** AC-3/AC-4: /api/aufgaben ohne Deckung wie bisher; Zeile; Uebergabe-Zaehlung; zuordnung-Tabelle unveraendert.
**Implementierer:** dienst.aufgaben fuegt "datev" nur bei Zahl > 0 ein (Test prueft set(daten)==set(vorher)|{datev}); zaehle_datev oeffnet mode=ro und legt nichts an, Tabelle fehlt: 0. lies_offene_zahlungen schliesst datev_deckung aus und wird von uebergaben.py:229 genutzt, daher zaehlen gedeckte nicht offen (test_156_ac4). zuordnung-Tabelle: Diff fasst sie nicht an; neue Tabelle wird erst bei erstem Eintrag angelegt. app.js zeigt Zeile ueber T-Katalog (el, .hinweis vorhanden), Gruppe sichtbar auch wenn nur Deckung da ist.
Code reference: src/belege/dienst.py:412
Code reference: src/belege/web/app.js:316
Code reference: src/belege/texte_de.py:140

### Runde 4
**Adversary:** AC-7 und Spec-Klarstellung zu F001: Bild per Read geprueft, Spec-Abschnitt Klarstellungen gelesen.
**Implementierer:** Bildschirmfoto adversary-screenshot.png zeigt erfundene Daten (Beispielbank AG), links unter "Zahlungen ohne Beleg" die Zeile "2 weitere liegen bei DATEV" bei 1 offener Zahlung. F001 ist per Spec-Klarstellung entschieden (Exit 1, nichts gespeichert, nur Fehlerart) und deckt sich mit dem Code.
Code reference: src/belege/cli.py:125

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Kein Sprachprofil konfiguriert (precondition_origins.default_lang) - keine Tabelle angehaengt.

## Verdict
**VERIFIED**

Alle AC-1 bis AC-6 durch Tests und Gegenproben belegt; 2170 bestanden, 3 uebersprungen (bestehende Skips), 0 fehlgeschlagen. Befund F001 (LOW, Spec-Klarstellung noetig): ist [erkennung] bestand gesetzt, der Ordner fehlt oder ist unlesbar, endet belege zuordnen mit Exit 1 und speichert auch die Archiv-Zuordnung nicht; Spec nennt nur "nicht gesetzt". Kein Bruch, Verhalten ist mit belege lesen konsistent.

## Geprüfte Dateien

- sha256:9c660bc1bd528aa1069a807c09e537ed321eca9ae7501dd49234d9971e3a6a5b  src/belege/cli.py
- sha256:abbe00cc5c05147de26174fcf8c7f98491b3edf4bba9489011e990b160423cdb  src/belege/dienst.py
- sha256:a58b577fc44b88209d324c77db12ae93ffb78c092fa1ae139f17f95b2f3fa16c  src/belege/texte_de.py
- sha256:a597e4b29cadd0159d13cad480802a8685a11cc57f396ee710dc9221d48e979b  src/belege/web/app.js
- sha256:1f91be843351f58536d4785b525ecc42d9fbe946f25a39778a09bf69a1629ad2  src/belege/zuordnung.py

## Prüfbasis

- base: b2b158a65800a061451c3cf53eaf5cb6d6554620
- blob:4114213d777d0f456dea80abd7d6da1d39aa397b  src/belege/cli.py
- blob:65756cfed2d301ca05269cf63173ec243f160cfb  src/belege/dienst.py
- blob:9a3a8a25bb047261a431d453ca2264cd3a660d18  src/belege/texte_de.py
- blob:b56e73674499ebc45b89f850d1996a3af971e191  src/belege/web/app.js
- blob:b965493da56cb4c896b080e03a84f7cc81f823e9  src/belege/zuordnung.py
- fp:fb9b27ebcf025ee9aa5e7506433365b4f5f35acc50d21d796e1c1a34c7e732a9  src/belege/cli.py
- fp:478623e0be91da178d5edce2bf987727308b932fe0c418a679059ce8be8358bf  src/belege/dienst.py
- fp:c3d5f2a3be50ea9a5dbfa2c68093eb3953c5c59c13f2180509a3be3973b89108  src/belege/texte_de.py
- fp:29f93b6bda4867be59345acf8cb92e686351ac77a9450cb4423c95a464432b4e  src/belege/web/app.js
- fp:32d570af4d8ad4295328518ac62b61728c10c32781db3906d6e2b5f676e1b7d4  src/belege/zuordnung.py

## Verdict
**VERIFIED**

AC-1 bis AC-7 belegt, F001 per Spec-Klarstellung geklaert; 2170 bestanden, 3 uebersprungen, 0 fehlgeschlagen.

## Geprüfte Dateien

- sha256:9c660bc1bd528aa1069a807c09e537ed321eca9ae7501dd49234d9971e3a6a5b  src/belege/cli.py
- sha256:abbe00cc5c05147de26174fcf8c7f98491b3edf4bba9489011e990b160423cdb  src/belege/dienst.py
- sha256:a58b577fc44b88209d324c77db12ae93ffb78c092fa1ae139f17f95b2f3fa16c  src/belege/texte_de.py
- sha256:a597e4b29cadd0159d13cad480802a8685a11cc57f396ee710dc9221d48e979b  src/belege/web/app.js
- sha256:1f91be843351f58536d4785b525ecc42d9fbe946f25a39778a09bf69a1629ad2  src/belege/zuordnung.py

## Prüfbasis

- base: b2b158a65800a061451c3cf53eaf5cb6d6554620
- blob:4114213d777d0f456dea80abd7d6da1d39aa397b  src/belege/cli.py
- blob:65756cfed2d301ca05269cf63173ec243f160cfb  src/belege/dienst.py
- blob:9a3a8a25bb047261a431d453ca2264cd3a660d18  src/belege/texte_de.py
- blob:b56e73674499ebc45b89f850d1996a3af971e191  src/belege/web/app.js
- blob:b965493da56cb4c896b080e03a84f7cc81f823e9  src/belege/zuordnung.py
- fp:fb9b27ebcf025ee9aa5e7506433365b4f5f35acc50d21d796e1c1a34c7e732a9  src/belege/cli.py
- fp:478623e0be91da178d5edce2bf987727308b932fe0c418a679059ce8be8358bf  src/belege/dienst.py
- fp:c3d5f2a3be50ea9a5dbfa2c68093eb3953c5c59c13f2180509a3be3973b89108  src/belege/texte_de.py
- fp:29f93b6bda4867be59345acf8cb92e686351ac77a9450cb4423c95a464432b4e  src/belege/web/app.js
- fp:32d570af4d8ad4295328518ac62b61728c10c32781db3906d6e2b5f676e1b7d4  src/belege/zuordnung.py

## Geprüfte Dateien

- sha256:9c660bc1bd528aa1069a807c09e537ed321eca9ae7501dd49234d9971e3a6a5b  src/belege/cli.py
- sha256:abbe00cc5c05147de26174fcf8c7f98491b3edf4bba9489011e990b160423cdb  src/belege/dienst.py
- sha256:a58b577fc44b88209d324c77db12ae93ffb78c092fa1ae139f17f95b2f3fa16c  src/belege/texte_de.py
- sha256:a597e4b29cadd0159d13cad480802a8685a11cc57f396ee710dc9221d48e979b  src/belege/web/app.js
- sha256:1f91be843351f58536d4785b525ecc42d9fbe946f25a39778a09bf69a1629ad2  src/belege/zuordnung.py

## Prüfbasis

- base: b2b158a65800a061451c3cf53eaf5cb6d6554620
- blob:4114213d777d0f456dea80abd7d6da1d39aa397b  src/belege/cli.py
- blob:65756cfed2d301ca05269cf63173ec243f160cfb  src/belege/dienst.py
- blob:9a3a8a25bb047261a431d453ca2264cd3a660d18  src/belege/texte_de.py
- blob:b56e73674499ebc45b89f850d1996a3af971e191  src/belege/web/app.js
- blob:b965493da56cb4c896b080e03a84f7cc81f823e9  src/belege/zuordnung.py
- fp:fb9b27ebcf025ee9aa5e7506433365b4f5f35acc50d21d796e1c1a34c7e732a9  src/belege/cli.py
- fp:478623e0be91da178d5edce2bf987727308b932fe0c418a679059ce8be8358bf  src/belege/dienst.py
- fp:c3d5f2a3be50ea9a5dbfa2c68093eb3953c5c59c13f2180509a3be3973b89108  src/belege/texte_de.py
- fp:29f93b6bda4867be59345acf8cb92e686351ac77a9450cb4423c95a464432b4e  src/belege/web/app.js
- fp:32d570af4d8ad4295328518ac62b61728c10c32781db3906d6e2b5f676e1b7d4  src/belege/zuordnung.py
