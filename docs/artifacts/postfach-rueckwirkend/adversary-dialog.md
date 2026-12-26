# Adversary Dialog — postfach-rueckwirkend
Spec: docs/specs/fast/postfach-rueckwirkend.md
Datum: 2026-12-26 07:00

## Checkliste
- [x] **AC-1:** Given `[zuordnung] ab` ist gesetzt / When `belege gmail --rueckwirkend` läuft / Then sucht Gmail ab dem Vortag dieses Datums, unabhängig vom Stand des letzten Laufs. — Beleg: AC-1-Beweis
- [x] **AC-2:** Given ein Anhang ist archiviert, weggelassen oder offen / When der Nachlauf (auch wiederholt) läuft / Then entsteht kein zweiter Archiv-, Index- oder Merklisten-Eintrag und die Entscheidung bleibt. — Beleg: AC-2-Beweis
- [x] **AC-3:** Given `[zuordnung] ab` fehlt oder `--seit` wird zusätzlich angegeben / When der Nachlauf startet / Then bricht er mit verständlicher Meldung ab, ohne Gmail oder Archiv anzufassen. — Beleg: AC-3-Beweis
- [x] **AC-4:** Given der tägliche Lauf ohne die neue Angabe / When er läuft / Then sucht er wie bisher seit dem letzten Lauf mit Überlappung; der Nachlauf verschiebt den Stand nur vorwärts auf seinen Beginn. — Beleg: AC-4-Beweis
- [x] **AC-6:** Given erfundene Mails mit erkennbarem Beleg und mit unklarem Anhang / When der Nachlauf läuft / Then liegt der Beleg im Archiv und der unklare Anhang unter den offenen Anhängen. — Beleg: AC-6-Beweis
- [ ] **AC-5:** (nachgelagert) Given der ausgelieferte Stand auf dem Server / When der Nachlauf einmal ausgeführt wird / Then endet er erfolgreich; Ergebnis steht qualitativ (ohne Zahlen) als Kommentar an #153. — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Gesamtlauf über qa_gate: 2160 passed, 1 skipped, 0 failed; gezielt -k 153: 10 passed. Rot-Protokoll vorher: 9 failed, 1 passed. Diff gelesen (cli.py, README.md, docs/einrichtung.md); scripts/taeglicher-lauf.sh unverändert. Forderung je Punkt: eigener Beweis mit erfundenen Daten.
**Implementierer:** (kein Einwand eingeholt, Kontext getrennt; Beweise aus Code und Proben)

Confirmation:
  AC: AC-1
  Code reference: src/belege/cli.py:42
  Evidence: AC-1-Beweis: Suchbeginn ist ab minus 1 Tag, überschreibt den Stand. Proben: ab=2027-01-01 (auch als TOML-Datum) sucht after:2026/12/31, ab=2028-03-01 sucht after:2028/02/29 (Schaltjahr), ab=2027-06-01 sucht after:2027/05/31, je mit und ohne früheren Lauf.
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: src/belege/cli.py:32
  Evidence: AC-3-Beweis: Prüfung steht vor oeffne, verbinde und lade_zustand, Rückgabe 2 mit Meldung; test_153_ac3 (ohne-startdatum, mit-seit) grün, keine Zugriffe, Stand bytegleich. Ausnahme leeres --seit siehe F001.
  Status: CONFIRMED

Confirmation:
  AC: AC-6
  Code reference: src/belege/cli.py:46
  Evidence: AC-6-Beweis: derselbe Aufruf gmail.importiere mit regeln, bestand und weglassen wie der tägliche Lauf; test_153_ac6 grün (Beleg im Archiv und Index, unklarer Anhang nur offen in der Merkliste).
  Status: CONFIRMED

### Runde 2
**Adversary:** Frühe Einigkeit angezweifelt; Grenzfälle in eigenen Proben (10 passed, Scratchpad): Probelauf vor Echtlauf, Abbruch mitten im Lauf, gleicher Anhang in zwei Mails, dreifache Wiederholung nach Weglassen, belegte Sperre, Startdatum in der Zukunft, veralteter Stand.
**Implementierer:** (kein Einwand eingeholt)

Confirmation:
  AC: AC-2
  Code reference: src/belege/cli.py:59
  Evidence: AC-2-Beweis: weglassen-Stand geht in importiere ein, vorlage.aktualisiere nutzt setdefault. Proben: nach --trocken und Echtlauf genau 1 Index- und 1 Merklisten-Eintrag; Abbruch beim zweiten Dokument und Neustart ergibt genau 2 Index-Zeilen; weggelassener Anhang bleibt nach 3 Nachläufen weggelassen; test_153_ac2 grün.
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: src/belege/cli.py:77
  Evidence: AC-4-Beweis: ohne Schalter bleibt seit = gmail.startdatum(zustand) (cli.py:40); Stand wird nur auf lauf_beginn gesetzt und nur bei schliesst_an. Liegt ab nach dem letzten Lauf, bleibt der alte Stand stehen (Probe: kein Sprung, keine Lücke); --trocken setzt keinen Stand; test_153_ac4 grün.
  Status: CONFIRMED

Finding:
  ID: F001
  Severity: LOW
  Category: edge_case
  Code reference: src/belege/cli.py:32
  Description: Die Prüfung nutzt den Wahrheitswert von args.seit. `--rueckwirkend --seit ""` (etwa leere Shell-Variable) bricht nicht ab, sondern läuft als normaler Nachlauf (Probe: Rückgabe 0, after:2026/12/31).
  Spec requirement: AC-3 - zusätzliches --seit führt zum Abbruch
  Conflict: Nur bei leerem Wert; kein Datenschaden, der Lauf entspricht dem ohne --seit.
  Remediation: `args.seit is not None` in der Prüfung.

Nebenbeobachtung (kein Befund gegen die Spec): docs/einrichtung.md nennt den Handaufruf ohne --ohne-browser. AC-5 ist nachgelagert und nicht geprüft.

### Nachprüfung F001
**Adversary:** F001 behoben: cli.py:32 prüft jetzt `args.seit is not None`. Eigene Probe mit leerem --seit (beide Schreibweisen): Rückgabe 2, keine Suche, Stand unverändert. Testfall mit-leerem-seit vorhanden, tests/test_cli.py 51 passed. docs/einrichtung.md nennt --ohne-browser. Das frühere F001 (LOW) ist damit erledigt.
**Implementierer:** Behebung geliefert.

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict

VERDICT: VERIFIED

AC-1, AC-2, AC-3, AC-4, AC-6 bewiesen (AC-5 nachgelagert, offen). F001 (LOW) behoben und nachgeprüft. Tests: 2161 passed, 0 failed, 1 übersprungen.

## Geprüfte Dateien

- sha256:ad5345633c6e7e8d126f26067243803014f42e23b90c6b5e7e57ea3d88a1e592  src/belege/cli.py

## Prüfbasis

- base: a43d3a749fab79336482d209ad4a472afd2f7609
- blob:0a5c4b82cce90cc60fd68191f97996446c6859d6  src/belege/cli.py
- fp:0dc8ec77758c26385916a80aa7387b958f7756c28b3accc9ff415c96ada2e49b  src/belege/cli.py

## Geprüfte Dateien

- sha256:b9dd20253eaf4d8a12a94939c19b806bac47fa9b8feb78a651690dc879a127db  src/belege/cli.py

## Prüfbasis

- base: a43d3a749fab79336482d209ad4a472afd2f7609
- blob:618d80db7b8f20449980468a06b988ea13e5e947  src/belege/cli.py
- fp:94dd60186db715d4469563579041094fcf71a878935833c9d39aa29561236db4  src/belege/cli.py
