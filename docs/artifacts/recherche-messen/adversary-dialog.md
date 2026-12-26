# Adversary Dialog — recherche-messen
Spec: docs/specs/fast/recherche-messen.md
Datum: 2026-12-26 23:39

## Checkliste
- [x] **AC-1:** Given zwei erfundene bestätigte Paare (Regel `nummer` mit „Musterhandel GmbH“, 119,00 EUR, und Regel `manuell` mit „Beispielwerk AG“, 59,50 EUR) mit ihren Rechnungsmails im `FakeGmail` und ein gemocktes `claude -p`, das jeweils den wahren Beleg mit 90 wählt / When `recherche.messen` läuft / Then zählt Gruppe P je ein richtig bei „Regel-Paare“ und bei „von Hand“, jeweils im Band von min(90, Deckel), und „wahrer Beleg unter Kandidaten“ 2. — Beleg: Tests test_messen_ac3/ac4/ac8/ac9 gruen
- [x] **AC-2:** Given ein Paar, dessen Mail auch eine zweite erfundene Rechnung über denselben Betrag enthält, und das Modell wählt in P die zweite / When gemessen wird / Then zählt es als falsch (Fehlgriff) in seinem Band, nicht als richtig. — Beleg: Tests test_messen_ac3/ac4/ac8/ac9 gruen
- [x] **AC-3:** Given ein Paar und das Modell wählt in der Gegenprobe einen übrig gebliebenen Kandidaten / When gemessen wird / Then zählt das als Fehlgriff in G, und die dem Modell vorgelegte Menge in G enthält weder die wahre Prüfsumme noch einen Kandidaten aus der Mail des wahren Belegs; bleibt nach dem Entfernen kein Kandidat, gibt es in G keinen Modellaufruf und die Zahlung zählt als „nicht gefunden“. — Beleg: Tests test_messen_ac3/ac4/ac8/ac9 gruen
- [x] **AC-4:** Given der Aussteller eines Paars ist nur über die Namensbrücke aus genau diesem Paar bekannt / When gemessen wird / Then trifft die Prüfung „aussteller“ für dieses Paar nicht zu (Namensbrücke ohne das gemessene Paar); stammt derselbe Name aus einem zweiten Paar, trifft sie zu. — Beleg: Tests test_messen_ac3/ac4/ac8/ac9 gruen
- [x] **AC-5:** Given Antworten des Modells ohne JSON, mit Kandidat außerhalb der Menge oder Exit-Code 1 / When gemessen wird / Then zählen sie als Fehler, die Messung läuft mit der nächsten Zahlung weiter und endet mit Exit-Code 0. — Beleg: Tests test_messen_ac3/ac4/ac8/ac9 gruen
- [x] **AC-6:** Given Kandidaten, deren höchster Deckel eindeutig ist, und ein Fall mit zwei gleich hohen Deckeln / When die Regel-Spalte gebildet wird / Then wählt die Regel im ersten Fall den Kandidaten mit Sicherheit = Deckel (mit Kappung 59 bei nahem zweiten) und im zweiten Fall keinen. — Beleg: Tests test_messen_ac3/ac4/ac8/ac9 gruen
- [x] **AC-7:** Given erfundene Ergebnislisten / When `recherche.schwellen` sie auswertet / Then gilt: kein Fehlgriff ab 80 und 12 richtige ab 80, aber ein Fehlgriff bei 75 ergibt `sicher = 80`; ein Fehlgriff bei 95 ergibt `sicher` leer; nur 9 richtige ergeben `sicher` leer; ohne jeden Fehlgriff ergibt sich nie ein Wert unter 60; `mittel` ist die niedrigste Bandgrenze unter `sicher` mit Präzision ≥ 90 % bei mindestens 10 richtigen, sonst leer; Fehlgriffe aus G zählen in beide Regeln. — Beleg: Tests test_messen_ac3/ac4/ac8/ac9 gruen
- [x] **AC-8:** Given ein Messlauf über die CLI (`belege recherche --messen --anzahl 2`) mit `[recherche] aktiv = false`, erfundenem Absender „Muster Versand“ und Betreff „Rechnung RE-2026-0042“ / When die Ausgabe geprüft wird / Then läuft die Messung trotz Schalter aus, die Ausgabe enthält Gruppen-, Band-, Prüfungs-, Schwellen- und Vergleichszeilen und „Nichts geändert.“, aber weder Absender, Betreff, Dateiname, Betrag, Gegenpartei noch Kennungen. — Beleg: Tests test_messen_ac3/ac4/ac8/ac9 gruen
- [x] **AC-9:** Given ein Messlauf mit Funden, Fehlgriffen und Fehlern / When danach `bewegungen.sqlite`, Zustandsdatei, Index und Archiv verglichen werden / Then sind sie byte-gleich unverändert und es gibt keine Tabelle `recherche`. — Beleg: Tests test_messen_ac3/ac4/ac8/ac9 gruen
- [x] **AC-10:** Given 3 bestätigte Ausgaben-Paare, ein Eingang, eine Sammelzahlung mit zwei Belegen und ein Paar mit Regel `name` / When mit `--anzahl 2` gemessen wird / Then werden genau die 2 neuesten bestätigten Ausgaben-Paare mit genau einem Beleg gemessen. — Beleg: Tests test_messen_ac3/ac4/ac8/ac9 gruen
- [x] **AC-11:** Given die Ergebnisse, bei denen die Regel ab ihrer Schwelle mindestens so viele richtige Funde hat wie das Modell / When die Vergleichszeile ausgegeben wird / Then lautet sie „Regel gleich gut oder besser“; hat das Modell mehr, nennt sie das Modell (nachgelagert für den echten Lauf: Ergebnis auf dem Server). — Beleg: Tests test_messen_ac3/ac4/ac8/ac9 gruen
- [ ] **AC-12 (nachgelagert):** Given der Hauptstand ist auf dem Server / When `belege recherche --messen` dort läuft / Then liegt die Ausgabe in `~/backups/recherche-messung-<Datum>.txt`, die Schwellen stehen nach der Schwellenregel und dem Vergleich in der Server-Konfiguration `[recherche]` (oder bleiben begründet leer), `[recherche] aktiv` bleibt `false`, und das Issue nennt nur das Urteil in Worten. — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Lecks und Schreibzugriffe. Namensbruecke: lernt _lerne(stoff, ohne=finom_id) das Paar selbst? Gegenprobe: bleibt die wahre Pruefsumme oder Mail-Kandidat drin? DB nur ro? Ausgabe nur Zahlen? --messen unabhaengig von aktiv?
**Implementierer:** _lerne filtert p[0] != ohne (Paar der Zahlung); G-Menge `rest` entfernt sha und Kandidaten mit mail_id der Index-Mail; _paare/_lernstoff oeffnen mit mode=ro, keine CREATE TABLE in messen; bericht gibt nur Zaehler; cmd_recherche prueft --messen vor recherche_aktiv. Tests test_messen_ac3/ac4/ac8/ac9 gruen (65 passed in test_recherche.py).
Code reference: src/belege/recherche.py:137
Code reference: src/belege/recherche.py:333

### Runde 2
**Adversary:** Schwellenregel an Randfaellen, selbst ausgefuehrt: schwellen(10x60)=(60,0); 9 richtige=(None,None); 10x59=(None,0) (Boden 60); 10x100 + Fehlgriff 95=(None,0); 12x80+Fehlgriff 75=(80,0); 18 richtig+2 falsch=90 % -> mittel 0, 17+2 (89,5 %) -> leer. Fehlgriffe aus G zaehlen als nicht richtig in beiden Wegen (bericht uebergibt a=="richtig"). Vergleich: Regel>=Modell oder Modell ohne Schwelle -> "Regel gleich gut oder besser". Grenzfall --anzahl -1: SQLite LIMIT -1 = unbegrenzt (LOW, kein Spec-Bruch).
**Implementierer:** Ergebnisse stimmen mit AC-7/AC-11 ueberein; Regel-Wahl _regel_wahl: Gleichstand oder Deckel 0 -> keine Wahl, Kappung 59 bei nahem Zweiten; AC-10 Filter (_BESTAETIGT, genau 1 Beleg, Completed/EUR/<0, LIMIT). Tests test_messen_ac6/ac7/ac10/ac11 gruen.
Code reference: src/belege/recherche.py:352
Code reference: src/belege/cli.py:240
Code reference: tests/test_recherche.py:739
Code reference: README.md:1
Code reference: docs/adr/0029-belegrecherche-durch-claude.md:1

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Gesamtlauf 2567 passed, 3 skipped, 0 failed. Keine Bruecke zum Paar, G ohne wahre Summe/Mail, Schwellenrandfaelle korrekt. Einziger Befund LOW (F001): --anzahl negativ = unbegrenzt (LIMIT -1), src/belege/cli.py:633.

## Geprüfte Dateien

- sha256:d23f5bb1558c249d4793d6309cd517e359a22852ce2abb61d41968af5ec8e1e3  README.md
- sha256:4179d4509b1211cb47121a04c270a44d1b39fb093b4daebad5e39b8c7ef5b7a6  docs/adr/0029-belegrecherche-durch-claude.md
- sha256:fbe1b0037902d02d8b96ebd9370cb51cc9b1f32d58c5bf3be7acce4fd19c1e67  src/belege/cli.py
- sha256:65fb0f76a15fb7bf08453e2ca8a02073ab61a9a7d10bd4a23ea24873c9ae3db5  src/belege/recherche.py
- sha256:d88e893473916f8d633c8aeae70142f027c44af8df878639ae5d3f6c74979df9  tests/test_recherche.py

## Prüfbasis

- base: fff48ac714e4483647e4fecd0ec0a0d9282748e0
- blob:ab5acf2119a1b7b62cf2e5d44301267d471a332a  README.md
- blob:bcfc16b0d8264c9d0b7360d0c09192a0110148fc  docs/adr/0029-belegrecherche-durch-claude.md
- blob:efd2a45fbd172ffba8838aceaca9c32b10bd6081  src/belege/cli.py
- blob:03a2794f5dd8a07bf21098608d585cfefbd5c928  src/belege/recherche.py
- blob:f07ad806f85e129f949fb7518319afc285368b32  tests/test_recherche.py
- fp:7d08f968bd06bd38ef4f8e9de72d77ddd5387f1bf25ec5108f3d3c34d61bb075  README.md
- fp:f4bfe12250b15bedeb0af4fda973275a57889644c4ea9738faf1b1919347cf1d  docs/adr/0029-belegrecherche-durch-claude.md
- fp:fdbb113e9b664f5fdef65e7858fe30d83da592dce9609c62d049c66592608cca  src/belege/cli.py
- fp:6beea9077f978e8cb2f02a0abd676fc442eaef3aa68038b73aea0ea0835e209d  src/belege/recherche.py
- fp:ae275d24c399439e41428ec9275b9e89665e7910d67df1e1e8c2d49ba47acb35  tests/test_recherche.py
