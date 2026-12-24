# Adversary Dialog — steuer-aufteilen-speicher
Spec: docs/specs/fast/steuer-aufteilen-speicher.md
Datum: 2026-12-24 14:34

## Checkliste
- [x] **AC-1:** Given ein offener Beleg „mehrere“ (7 % und 19 %, 39,25 €) / When `entscheide` mit zwei gültigen Teilen (21,40 € bei 7 %, 17,85 € bei 19 %, berechnete Steuer) aufgerufen wird / Then ist die Entscheidung mit diesen Teilen gespeichert und `gebuchte` liefert den Beleg als gebucht mit genau diesen Teilen samt Steuer, nicht als offen „mehrere Steuersätze“.
- [x] **AC-2:** Given derselbe Beleg / When Teile mit falscher Summe, doppeltem Schlüssel, unbekanntem Schlüssel, Betrag ≤ 0, nicht ganzzahligem Betrag, leerer Liste, Steuer mit mehr als 10 Cent Abstand, negativer Steuer oder Steuer ≠ 0 bei leerem Schlüssel übergeben werden / Then wirft `entscheide` ValueError und `entscheidung` bleibt leer.
- [x] **AC-3:** Given eine Steuer mit genau 1 Cent Abstand zur Berechnung (1,41 € statt 1,40 €) / When gespeichert wird / Then wird sie angenommen und unverändert gespeichert; bei 11 Cent Abstand wird sie abgelehnt.
- [x] **AC-4:** Given ein Beleg mit nur einem Steuersatz oder ohne bekannten Betrag / When Teile übergeben werden / Then wird abgelehnt (ValueError); Given „mehrere“ ohne `teile` / Then wirkt `entscheide` wie bisher (keine Teile gespeichert, Beleg bleibt offen „mehrere Steuersätze“).
- [x] **AC-5:** Given der Dienst / When der Entscheiden-Aufruf Teile enthält / Then antwortet er bei gültigen Teilen 200 und speichert sie, bei ungültigen Teilen oder falscher Form (Teile keine Liste, Eintrag ohne Betrag, Betrag als Text) 400 `werte` und speichert nichts; ein Aufruf ohne Teile wie bisher.
- [x] **AC-6:** Given ein so entschiedener Beleg / When das Quartalspaket entsteht / Then enthält der DATEV-Stapel je Teil einen Posten mit eigenem Betrag und BU zum selben Beleg, die Summe ist das Belegbrutto, und eine von der Berechnung abweichende Steuer steht in der Textliste hinter dem Posten; bei berechneter Steuer steht dort kein Zusatz.
- [x] **AC-7:** Given eine Datenbank aus altem Stand ohne Spalte `entscheidung.teile` / When BuHa, der tägliche Lauf (`entscheide`) oder `gebuchte` sie öffnet / Then läuft alles ohne Fehler, alte Entscheidungen gelten als ohne Teile, die Spalte wird beim schreibenden Öffnen nachgerüstet.
- [x] **AC-8:** Given offene Belege / When `offene` aufgerufen wird / Then enthält ein „mehrere“-Beleg `saetze` und die `teile` des Vorschlags, alle anderen Belege unverändert.

## Dialog

### Runde 1
**Adversary:**
Nachpruefung der behobenen Befunde F001/F002 der Runde 1 (Protokoll adversary-dialog-runde1). Lauf test_buchungen/test_datev/test_dienst: 395 passed; `-k test_3_f00`: 3 passed. Eigene Versuche mit erfundenen Daten: Scratchpad adv2/v.py.
- F001 behoben: `_in_euro` entfernt bei Teilen `steuer`; Versuch 2140/1785 mit Euro 2000 -> Teile 1090/910, Summe 2000 = Euro-Betrag, kein Schluessel `steuer`; `_steuer_notiz` liefert ohne `steuer` leer (Test test_3_f001_teile_ohne_steuer_nach_euro_umrechnung_kein_zusatz). Ohne Teile (nur `betrag`) und Einzelteil-Vorschlag ohne Steuer: unveraendert (Versuch 2 und 3, `pop` ist dort ohne Wirkung). Die gespeicherte Entscheidung bleibt unberuehrt (Aenderung nur am Antwort-Dict `w`, kein Schreibzugriff).
Code reference: src/belege/buchungen.py:70
- F002 behoben: `_pruefe_teile` prueft `isinstance(s, str)` vor `set()`/Lookup; Versuch mit Liste, Zahl, Dict, bytes, float, bool als Schluessel -> je ValueError (kein TypeError); Test test_3_f002 prueft zusaetzlich 0 Zeilen in `entscheidung`.
Code reference: src/belege/buchungen.py:133
- AC-1 bis AC-8: durch die Tests test_3_ac1 bis test_3_ac8 (tests/test_buchungen.py, test_datev.py, test_dienst.py) weiter gruen; Runde-1-Beweise bleiben gueltig, die Aenderung beruehrt nur `_in_euro` und die Schluesselpruefung.
- AC-6 Nebenwirkung: Posten nach Euro-Umrechnung haben BU weiter, Notiz leer; Teile ohne Euro-Umrechnung behalten Zusatz bei abweichender Steuer (Test test_3_ac6 gruen).
Code reference: src/belege/datev/paket.py:195
- Fremde Dateien: src/belege/cli.py nicht Teil von #3 (Ticket #6).
Code reference: src/belege/cli.py:24
- Fremde Dateien: src/belege/kontierung.py nicht Teil von #3 (Ticket #6).
Code reference: src/belege/kontierung.py:44
- Fremde Dateien: src/belege/texte_de.py nicht Teil von #3 (Ticket #6).
Code reference: src/belege/texte_de.py:446
- Dienst-Pfad unveraendert: src/belege/dienst.py prueft `schluessel` bereits als str.
Code reference: src/belege/dienst.py:543
**Implementierer:**
Im Auftrag keine Antwort moeglich (Pruefung ohne Rueckfrage).

### Runde 2
**Adversary:**
Angriff auf Nebenwirkungen der Korrektur: (a) `_in_euro` mutiert nur frisch aus JSON gebaute Dicts, kein geteilter Zustand; (b) Rest auf letzten Teil bleibt wie zuvor (Summe = Euro-Betrag in allen Versuchen); (c) Euro-Betrag so klein, dass ein Teil 0 wird: Verhalten wie vor der Korrektur, nicht neu; (d) Steuer entfaellt nach Umrechnung bewusst, DATEV rechnet ueber BU selbst (Klarstellung in der Spec). Kein neuer Befund.
Code reference: src/belege/buchungen.py:62
**Implementierer:**
Im Auftrag keine Antwort moeglich.

## Herkunft der Vorbedingungen

Alle Vorbedingungen mit erfundenen Daten selbst hergestellt (Scratchpad adv2/v.py und Test-Fixtures); kein echter Bestand.

## Verdict

VERDICT: VERIFIED

Befunde: keine neuen; F001 und F002 behoben.

## Geprüfte Dateien

- sha256:635e25dcc4a4337080fc8545c63a3e5a79c89e2d49b1fb6c12207258b027efe8  src/belege/buchungen.py
- sha256:ac7474f11afbaee5c7e840176d05c8c664838938bb0b1afec37c6a997469f28d  src/belege/cli.py
- sha256:cbbbf4d75a8ad7762a297d59876ff24eccb6eb034e6f207b1a35006f97d529fa  src/belege/datev/paket.py
- sha256:37961c02ea41e8acb1aa7cc0b0b1f9be458171ed941933cf07ea74526a600a4a  src/belege/dienst.py
- sha256:b15327179b5d0f79f2263ecc39bacc17861a1defc36554c7288e05d3c8ec3a5c  src/belege/kontierung.py
- sha256:b9d4f7192fa5160bad8a263cd88d941a796d1ed1a91d56a1cb515fed95fafc4b  src/belege/texte_de.py

## Prüfbasis

- base: ee031d52a2875372e41e35621fe6f79ffc74fc0a
- blob:1ba2cec770ea60b7f57ea9e071a6512e176273db  src/belege/buchungen.py
- blob:9cd1851444aeb74f5b529ec87d90e8c4091d7d87  src/belege/cli.py
- blob:5900387895890b33388ee617527febaeb3764616  src/belege/datev/paket.py
- blob:d6a64d7bd19c223e3e277f3965e6a50f5b810682  src/belege/dienst.py
- blob:634ff746102e9072bfc05f269ac3657f4fc49f17  src/belege/kontierung.py
- blob:1fccde4c252666ed981553be21202fd31cf342c3  src/belege/texte_de.py
- fp:851c5952e19f6a3d3c7b31e12a3cf1c86248f1844f08376787bea6c1888871e9  src/belege/buchungen.py
- fp:0c2d04694d9bfa54ba92f02e70cc506b6443df9945d4f3d8a76087eb1f5f376c  src/belege/cli.py
- fp:5654e4131f8dbf00f904efaa2a8e456f1f327c9123974d3e48639cbce2aaaeef  src/belege/datev/paket.py
- fp:2ad3ffee55ba4969b65f8c1298f542e7d03a135d58e24adbf9edb2fdf3b96406  src/belege/dienst.py
- fp:751cd8d2017aa4b2c3c2eea2c4ac7600d88d64d8153790e54a71dad0da99e467  src/belege/kontierung.py
- fp:d4c034e604d6a400cf6f15242ce7a53edd2ee2ebe7b4b870978cd40b57343708  src/belege/texte_de.py
