# Adversary Dialog — anhang-zahlung-vorschlaege
Spec: docs/specs/fast/anhang-zahlung-vorschlaege.md
Datum: 2026-12-26 21:45

## Checkliste
- [x] **AC-1:** Given ein offener Anhang und Zahlungen ohne Beleg mit gleichem Betrag, mit Nummer im Zweck, mit passendem Namen und unpassende / When `zuordnung.zahlungsvorschlaege` bewertet / Then liefert sie höchstens drei Zahlungen in der Reihenfolge Nummer vor Betrag vor Name mit `gruende` und `tage`, und genau die Zahlungen, die `vorschlaege` für diesen Anhang ebenfalls vorschlagen würde. — Beleg: Code reference: src
- [x] **AC-2:** Given `/api/aufgaben` mit einem offenen Anhang, einer offenen Mail und Zahlungen ohne Beleg / When gelesen wird / Then trägt jeder Eintrag in `stapel` `zahlungen` mit den passenden Zahlungen; zugeordnete, „Kein Beleg nötig“ und DATEV-gedeckte Zahlungen fehlen, und die Einträge enthalten keine Pfade oder Mail-Kennungen. — Beleg: Code reference: src
- [x] **AC-3:** Given die Web-App (Desktop) mit einem offenen Anhang und einer offenen Mail, je mit passenden Zahlungen / When der Anhang bzw. die Mail gewählt ist / Then steht der Kasten „Gehört zu einer Zahlung?“ mit je Zeile Gegenpartei, Marken, Betrag, Datum, „Ansehen“ und „Zuordnen“, und der Knopf heißt „Ohne Zahlung archivieren“; ohne passende Zahlung fehlt der Kasten und der Knopf heißt „Archivieren“. — Beleg: Code reference: src
- [x] **AC-4:** Given der Kasten bei einem Anhang oder einer Mail / When „Zuordnen“ geklickt wird / Then liegt die Datei bzw. Mail unverändert im Archiv, Anhang und Zahlung verschwinden aus den Listen, die Leiste zeigt „Beleg zugeordnet: {name}“; bei Abweisung steht der Satz im Kasten, der Anhang bleibt gewählt, nichts wird geschrieben. — Beleg: Code reference: src
- [x] **AC-5:** Given der Kasten / When „Ansehen“ bei einer Zahlung geklickt wird / Then ist diese Zahlung in der Liste gewählt und ihre Ansicht zeigt sie; „Ohne Zahlung archivieren“ archiviert wie bisher „Archivieren“ (mit Rückfrage, ADR-0008). — Beleg: Code reference: src

## Dialog

### Runde 1
**Adversary:** AC-1 und Regeln: Gleichstand, mehr als 3 Treffer, leere Zahlungen, fehlendes Datum/Betrag, Gleichheit mit `vorschlaege`. Eigenes Skript: 8 Zahlungen (Nummer-Treffer, Name im Fenster, 3x nur Betrag gleicher Abstand, Datum None/kaputt, Betrag 0), leere Liste, Kandidat ohne Angaben.
**Implementierer:** Ergebnis ['c','e','d'] (Nummer vor Name+Betrag vor Betrag, hoechstens 3); leere Liste -> []; Kandidat ohne Angaben -> []; Gleichstand sortiert nach finom_id (a vor b); je Zahlung gilt bool(vorschlaege)==bool(zahlungsvorschlaege) und tage gleich (2/2, 1/1, 0/0, None/None); keine Ausnahme bei Datum None/kaputt. Beide Funktionen nutzen `_bewerte`.
Code reference: src/belege/zuordnung.py:164
**Adversary:** AC-2 und Datenschutz in /api/aufgaben: weggelassene Anhaenge, Mail ohne Anhang, Pfade/Mail-Kennungen, Stapel ohne Kandidat.
**Implementierer:** `_vorschlaege` setzt `s["zahlungen"]` fuer jeden Stapeleintrag (leer, wenn sha nicht in `offen`); Zahlungen sind dieselbe Liste `zahlungen` (zugeordnete/kein Beleg/DATEV bereits gefiltert); nur Felder finom_id, gegenpartei, zweck, betrag, datum, gruende, tage. Test test_171 in tests/test_dienst.py prueft Feldmenge STAPEL_FELDER|{"zahlungen"}, weggelassener fehlt, keine Pfade/mail_id/teil_id im Text.
Code reference: src/belege/dienst.py:457
**Adversary:** Texte wortlich, GoBD, kein neuer Weg.
**Implementierer:** texte_de.py enthaelt alle fuenf Texte wortlich; Zuordnen nutzt unveraendert zahlungPfad(p,'zuordnen'); kein Schreibcode in zuordnung/archiv geaendert (Diff nur lesende Funktionen); Test prueft Archivdatei byteweise gleich dem Original.
Code reference: src/belege/texte_de.py:84

### Runde 2
**Adversary:** AC-3 bis AC-5 UI: Kasten bei Anhang und Mail, Knopfname je nach Kasten, Fehlerweg, Sperre waehrend Anfrage, Ansehen, Rueckfrage, Wechsel der Auswahl waehrend Anfrage; Regression #167.
**Implementierer:** Lauf `tests/test_oberflaeche.py`: 519 passed, 1 skipped (vorhandener WebKit-PDF-Skip, Zeile 2736, nicht aus #171). `tests/test_zuordnung.py` + `tests/test_dienst.py`: 496 passed. Vier neue Playwright-Tests test_171_ac3/ac4(2)/ac5 gruen. Code: zahlungenZeigen setzt Knopfname per dataset.t, filtert Zahlungen gegen die Liste, im Fehlerfall wird nur bei `offen === v.sha256` neu gezeichnet (Anhang bleibt gewaehlt); alle `.vorschlaege .vorschlag button` werden waehrend der Anfrage gesperrt; `zuordnung.vorschlaege`/#167-Pfad bleibt mit vomAnhang=false unveraendert. Die komplette Suite lief wegen Mehrfachlast nur dateiweise: Dateien tests/test_zuordnung.py, test_dienst.py, test_oberflaeche.py; uebrige Dateien (ohne Bezug zum Diff) nicht erneut gelaufen.
Code reference: src/belege/web/app.js:590

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`); Spec verlangt keine Tabelle.

## Verdict
**VERIFIED**

Alle 5 Punkte durch Test und Code belegt; keine Befunde ausser LOW (Gesamtsuite nur dateiweise gelaufen).

## Geprüfte Dateien

- sha256:2a31bba7a929bdd230bbe5a16fd7bd5733728483dfd0d7fcf550fd1242fdf091  src/belege/dienst.py
- sha256:6012fecac2f60b035f12779d4d81965dfba253ee3795c68c660315cb06a1ed21  src/belege/texte_de.py
- sha256:ac59419eabe8bfcd9b2513342df18761f9b03189eb24912afb2abaa5b2dbca67  src/belege/web/app.js
- sha256:2bc7078af818317b2ee721abee0b42a634627bb3ac458698d47b51cfc3f1d727  src/belege/zuordnung.py

## Prüfbasis

- base: 96fabd47563e00d6a2c77c8b3a063cb078606f9c
- blob:6d937267e5383e07e583f8e88cf2d5226b7a5732  src/belege/dienst.py
- blob:5680aa00af5f461735146c3548c387d65fbda451  src/belege/texte_de.py
- blob:1696f4c1fc1ea589d7fa26ffe66d31fe3507a8f0  src/belege/web/app.js
- blob:a33b261226a10162b5689867d57b94d50a623fcf  src/belege/zuordnung.py
- fp:e0b476e77f6bd19574edd49bf3f6bcae4a2edf89230794586183919b5abc5bae  src/belege/dienst.py
- fp:c9b4d7859bfa65e23d7f467bb92221e84f9f99f504bb39a8086e964975762985  src/belege/texte_de.py
- fp:33697b5862a05fd558012831654e545198fae3e38399c224b2df7eefbfae7cd1  src/belege/web/app.js
- fp:5576b3ebea75d1f71b2e4b51b60b635c32bce16f0998a90de779f05ce548d0a1  src/belege/zuordnung.py
