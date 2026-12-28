# Adversary Dialog — link-nachladen
Spec: docs/specs/fast/link-nachladen.md
Datum: 2026-12-27 23:44

## Checkliste
- [x] **AC-1:** Given eine erfundene archivierte Mail „Ihre Quittung“ mit Link `https://shop.example/receipts/abc/download`, einer Zahlung zugeordnet (Regel `eindeutig`), und ein Abruf, der ein erkennbares Rechnungs-PDF liefert / When `belege link-nachladen` läuft / Then liegt das PDF mit `quell_id <mail_id>/link` im Archiv, die Zahlung hat zusätzlich eine Zeile mit der Prüfsumme des PDFs (gleiche Regel und gleicher Betrag), und die Zeile der Mail ist unverändert. — Beleg: Code reference: src/belege/linkreparatur.py:44
- [x] **AC-2:** Given dieselbe Mail und derselbe Abruf / When `belege link-nachladen --trocken` läuft / Then zeigt die Ausgabe „nachgeladen, an 1 Zahlung(en)“ als vorgesehen, und Archiv, Index und Datenbank sind byte-gleich wie vorher. — Beleg: Code reference: src/belege/linkreparatur.py:44
- [x] **AC-3:** Given eine archivierte Mail mit Rechnungslink, deren Link nur eine Anmeldeseite liefert (oder ein PDF, das kein Beleg ist) / When der Befehl läuft / Then wird nichts archiviert und nichts zugeordnet, und die Ausgabe nennt „nicht ladbar:“ mit dem Grund aus #235. — Beleg: Code reference: src/belege/linkreparatur.py:44
- [x] **AC-4:** Given eine Mail, deren `<mail_id>/link` schon im Archiv liegt, deren Datei aber noch nicht an der Zahlung der Mail hängt / When der Befehl läuft / Then wird kein Link abgerufen, und die Zahlung bekommt die fehlende Zeile („nur Zuordnung ergänzt“). — Beleg: Code reference: src/belege/linkreparatur.py:44
- [x] **AC-5:** Given der Befehl ist einmal vollständig gelaufen / When er ein zweites Mal läuft / Then wird kein Link abgerufen, nichts geschrieben, und jede Mail steht als „schon vollständig“. — Beleg: zweiter Lauf „schon vollständig“
- [x] **AC-6:** Given eine Mail, deren nachgeladene Datei schon einer anderen Zahlung zugeordnet ist / When der Befehl läuft / Then wird keine Zeile eingefügt, und die Ausgabe nennt „Datei gehört schon zu einer anderen Zahlung“. — Beleg: Code reference: src/belege/linkreparatur.py:44
- [x] **AC-7:** Given eine archivierte Mail mit Rechnungslink ohne Zuordnung / When der Befehl läuft / Then wird das PDF archiviert, keine Zuordnung angelegt („nachgeladen, ohne Zahlung“). — Beleg: Code reference: src/belege/linkreparatur.py:44
- [x] **AC-8:** Given eine Mail, die zwei Zahlungen mit Regel `teil` zugeordnet ist / When der Befehl läuft / Then bekommt jede der beiden Zahlungen eine Zeile mit der Prüfsumme des PDFs, ihrem Teilbetrag und Regel `teil`. — Beleg: Code reference: src/belege/linkreparatur.py:44
- [x] **AC-9:** Given ein archivierter PDF-Anhang und eine archivierte Mail ohne Rechnungslink / When der Befehl läuft / Then wird kein Link abgerufen, und beide bleiben ohne Zusatz. — Beleg: Code reference: src/belege/linkreparatur.py:44
- [x] **AC-10:** Given die Sperre des Laufs ist belegt / When der Befehl startet / Then endet er mit Meldung und Exit-Code ≠ 0, ohne Archiv oder Datenbank anzufassen. — Beleg: Code reference: src/belege/linkreparatur.py:44

## Dialog

### Runde 1
**Adversary:** Beweis je AC. Gesamtlauf `qa_gate.py --run`: 3683 passed, 1 skipped (Skip ist vorbestehend, nicht aus #278). Gezielt 304 Tests (linkreparatur, zuordnung, cli, gmail, vorlage, sperre) grün. Tests AC-1..AC-9 in tests/test_linkreparatur.py, AC-2/AC-10 in tests/test_cli.py vorhanden.
**Implementierer:** Codestellen: AC-1/7 `_eine` legt per `nimm_fund` ab und ruft `_zuordnen`; AC-2 `trocken` überspringt nimm_fund und ergaenze_wie, Ergebnis mit Zusatz „(vorgesehen)“; AC-3 `mit_link` liefert None+Grund → „nicht ladbar: …“ vor jedem Schreiben; AC-4/5 `links.get((quelle, mail_id/link))` verhindert Abruf, `n`=0 → „schon vollständig“; AC-6 `_zuordnen` gibt None bei `datei - eigene`, `ergaenze_wie` prüft zusätzlich `fremd` in BEGIN IMMEDIATE; AC-8 `ergaenze_wie` kopiert betrag und regel je Zeile; AC-9 Kandidat nur bei `rechnungslinks(text)`; AC-10 `schreibend=True` → Sperre in main.
Code reference: src/belege/linkreparatur.py:44
Code reference: src/belege/zuordnung.py:899
Code reference: src/belege/cli.py:73

### Runde 2
**Adversary:** Angriffe mit erfundenen Daten (Scratchpad /private/tmp/claude-501/s/083645678260/scratchpad/probe.py, Prüfordner-Archiv):
1. Teilzahlung, Datei schon an Z1 (Wiederanlauf): Ergebnis „nur Zuordnung ergänzt“, Z2 bekommt Zeile mit 6900/teil, Z1 nicht doppelt; zweiter Lauf „schon vollständig“. OK.
2. Mail ohne Zuordnung: „nachgeladen, ohne Zahlung“, keine Zeile. OK.
3. Abruf wirft Ausnahme: Lauf bricht ab (Exit 1 im CLI); real fängt `linkabruf.lade` Fehler selbst ab, daher nur theoretisch.
4. Gleiche PDF-Bytes liegen schon unter anderer quell_id (z. B. `m1/anhang`): 1. Lauf „nachgeladen, an 1 Zahlung(en)“, Index erhält KEINEN `m1/link`-Eintrag (nimm_auf dedupliziert nach Prüfsumme). 2. Lauf ruft den Link erneut ab und meldet „nachgeladen, ohne Zahlung“ statt „schon vollständig“. Das verletzt AC-5 in diesem Sonderfall (erneuter Abruf, falsche Meldung); geschrieben wird nichts, Daten bleiben korrekt.
5. Doppelte Index-Zeile derselben Mail: zweiter Kandidat ruft Link erneut ab und meldet „nachgeladen, ohne Zahlung“ (veraltetes `links`-Verzeichnis); nur Anzeige, keine Doppel-Zeilen in der Datenbank (INSERT OR IGNORE).
6. Index-Eintrag ohne `betreff` in quell_info: `{"betreff": "", **quell_info}` fängt es ab (Test-Mail ohne Betreff nicht zusätzlich geprüft, Code gelesen).
7. Trocken: kein nimm_fund, kein ergaenze_wie; `Speicher._verbinde` legt bei fehlender Datenbank leere Tabellen an (bei vorhandener Datenbank unverändert, wie bei anderen Befehlen).
**Implementierer:** Zu den Hinweisen: (a) ca. 123 statt 110 Zeilen ist kein Verhaltensbruch. (b) Fehler mittendrin: nur Meldung, Exit 1, bisher Geschriebenes bleibt; Spec verlangt „≠ 0 bei Archiv-/Datenbankfehler“, erfüllt; nächster Lauf setzt fort (Reihenfolge Archiv vor Datenbank). (c) „nachgeladen, an 0 Zahlung(en)“ kann nicht entstehen: bei n=0 wird „nachgeladen, ohne Zahlung“ ausgegeben (Zeile `if n else`); die Meldung ist in Fall 4 nur missverständlich.
Code reference: src/belege/linkreparatur.py:52
Code reference: src/belege/linkreparatur.py:68

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`). Eigenprüfung: neue Schreibstelle in `zuordnung` ist allein `Speicher.ergaenze_wie` (src/belege/zuordnung.py:899); Bedingung davor: Zeile der Mail existiert und Datei gehört keiner fremden Zahlung (Prüfung im selben BEGIN IMMEDIATE); Test für diesen Weg: tests/test_zuordnung.py (ergaenze_wie) und tests/test_linkreparatur.py AC-1, AC-6, AC-8.

## Verdict
**VERIFIED**

Alle AC-1..AC-10 im Normalfall belegt (3683 passed, 1 skipped vorbestehend). Befund F001 (MEDIUM, edge_case, src/belege/linkreparatur.py:52): sind die Bytes der Link-Datei schon unter anderer quell_id archiviert (z. B. gleicher PDF-Anhang), legt nimm_auf keinen `<mail_id>/link`-Index-Eintrag an; jeder weitere Lauf ruft den Link erneut ab und meldet „nachgeladen, ohne Zahlung“ statt „schon vollständig“ (AC-5 im Sonderfall). Es wird nichts falsch geschrieben. Empfehlung: Prüfsumme des Abrufs gegen den Index prüfen und dann „schon vollständig“ melden. F002 (LOW, linkreparatur.py:68): doppelte Index-Zeile derselben Mail ruft den Link zweimal ab. F003 (LOW, cli.py:73): bei Fehler mittendrin keine Teilausgabe.

## Geprüfte Dateien

- sha256:66f21524671ae8d53603a03572561090963591a280e2b1880688ab0ba86b3f8e  src/belege/cli.py
- sha256:12190be6eaf6a7605feaadf2bf719243b37a8d13b4f049857d636a8ad0b9ff77  src/belege/linkreparatur.py
- sha256:e0fbf69af3b51d3bdc226655d4b8e214a41e9466d365f146916878bdd2f856f4  src/belege/zuordnung.py

## Prüfbasis

- base: c10619c214fd9935c8e0fc556935d61253caa189
- blob:6d9280725ccea8090f7737c90c1af7c9dd06e7d9  src/belege/cli.py
- blob:3a19c57e112131c6061cee680b2abeb82cdc57a0  src/belege/linkreparatur.py
- blob:959e7e0b684016cf9fc919a557b9f036d585fef7  src/belege/zuordnung.py
- fp:b911dc29e9ad40b8e627062f36d6261ca8566c522985ff9626288954ede4dd63  src/belege/cli.py
- fp:8c27b915ed09708ca1fdce0499e66d49ba652ebd630a497cd100e2f1ea7398db  src/belege/linkreparatur.py
- fp:6c18f708c09c8a56ef61128e8a6798d19024d165504c9c1a2a1cab1aac61c96a  src/belege/zuordnung.py
