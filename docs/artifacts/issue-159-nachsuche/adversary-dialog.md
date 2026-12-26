# Adversary Dialog — issue-159-nachsuche
Spec: docs/specs/fast/nachsuche-belegquelle.md
Datum: 2026-12-26 18:07

## Checkliste
- [x] **AC-1:** Given erfundene Paare, bei denen zwei Belege der Gegenpartei „Beispiel Hosting GmbH“ aus Mails von `rechnung@beispiel-hosting.test` stammen / When die Quelle abgeleitet wird / Then liefert sie für diese Gegenpartei genau diese Adresse, Belege aus anderen Quellen als `gmail` zählen nicht. — Beleg: 216 passed
- [x] **AC-2:** Given eine Absenderadresse, deren Belege zu zwei verschiedenen Gegenparteien gehören (Weiterleitung) / When die Quelle abgeleitet wird / Then fehlt diese Adresse bei beiden Gegenparteien. — Beleg: 216 passed
- [x] **AC-3:** Given eine offene Zahlung an „Beispiel Hosting GmbH“ am 2026-03-10 mit bekannter Adresse / When `nachsuchen` läuft / Then fragt das Fake-Postfach genau `from:(rechnung@beispiel-hosting.test)` mit `after:2026/01/08` und `before:2026/03/19` ohne Label-Filter ab. — Beleg: 216 passed
- [x] **AC-4:** Given im Fake-Postfach liegt dazu eine ungekennzeichnete Mail mit erkennbarer Rechnung und eine mit unklarem Anhang / When `nachsuchen` läuft / Then liegt die Rechnung im Archiv (`quelle=gmail`) und der unklare Anhang unter den offenen Anhängen. — Beleg: 216 passed
- [x] **AC-5:** Given ein Anhang ist schon archiviert oder weggelassen / When `nachsuchen` ihn findet (auch wiederholt) / Then entsteht kein zweiter Archiv-, Index- oder Merklisten-Eintrag und die Entscheidung bleibt. — Beleg: 216 passed
- [x] **AC-6:** Given eine offene Zahlung, deren Fenster abgelaufen ist (heute > Zahltag + 8) und deren Adressen schon durchsucht sind / When `nachsuchen` erneut läuft / Then stellt es für sie keine Anfrage; kommt eine neue Adresse hinzu, sucht es nur mit dieser. — Beleg: 216 passed
- [x] **AC-7:** Given offene Zahlungen ohne bekannte Quelle, mit leerer Gegenpartei oder an einen Zahlungsdienst / When `nachsuchen` läuft / Then stellt es für sie keine Anfrage. — Beleg: 216 passed
- [x] **AC-8:** Given `[zuordnung] ab` fehlt / When `nachsuchen` startet / Then endet es mit Exit 0 und Hinweis, ohne Gmail, Archiv oder Zustand anzufassen. — Beleg: 216 passed
- [x] **AC-9:** Given `--trocken` / When `nachsuchen` läuft / Then wird nichts archiviert und kein Zustand gespeichert; die vorgesehenen Funde werden nur gezählt. — Beleg: 216 passed
- [x] **AC-10:** Given der tägliche Lauf / When er läuft / Then ruft er `nachsuchen` nach `finom` und vor `zuordnen` auf; scheitert `nachsuchen`, gibt es keinen Erfolgsstempel. — Beleg: 216 passed
- [x] **AC-11:** Given ein Lauf von `nachsuchen` / When er sein Protokoll schreibt / Then enthält es nur Zahlen, keine Adresse, keinen Betreff, keinen Betrag und keine Gegenpartei. — Beleg: 216 passed
- [ ] **AC-12 (nachgelagert):** Given der ausgelieferte Stand auf dem Server / When `belege nachsuchen` einmal läuft / Then endet es erfolgreich; das Ergebnis steht qualitativ (ohne Zahlen und Namen) als Kommentar an #159. — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Nur Umnummerierung 0024 -> 0026? Verhaltensänderung eingeschmuggelt?
**Implementierer:** Zeitstempel: cli.py 17:38 und tests 17:37 liegen vor dem Dialog (18:01); nur nachsuche.py wurde danach (18:02) berührt, dort ändert sich laut Prüfung nur die Docstring-Zeile 1 (ADR-0026). grep 0024 in src/tests/scripts/README/einrichtung/ADR 0026: keine Rest-Treffer (nur unrelated Konto 70024). Gezielte Tests: 216 passed (test_nachsuche, test_gmail, test_cli, test_vorlage, test_zuordnung, test_taeglicher_lauf). AC-1..AC-11 unverändert durch Tests belegt; AC-12 nachgelagert.
Code reference: src/belege/eingang/nachsuche.py:1
Code reference: src/belege/cli.py:90

### Runde 2
**Adversary:** Zweite Runde: Stehen im Quellcode noch Verweise auf ADR-0024, oder passt cli.py zum Dialog (Befehl nachsuchen, Reihenfolge im Lauf)?
**Implementierer:** grep ADR-0024 in src, tests, scripts, README, einrichtung: 0 Treffer. cli.py enthält cmd_nachsuchen und Parser-Eintrag unverändert zum Stand des Hauptdialogs (mtime vor Dialog); scripts/taeglicher-lauf.sh ruft nachsuchen nach finom und vor zuordnen auf (Tests AC-10 grün).
Code reference: src/belege/cli.py:90
Code reference: src/belege/eingang/nachsuche.py:1

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Keine neuen Vorbedingungen: seit der Hauptprüfung nur Dokumentation und Docstring geändert; kein Schreibpfad neu.

## Verdict
**VERIFIED**

Nur ADR-Umnummerierung (0024 -> 0026) in Doku und Docstring; keine Verhaltensänderung; 216 gezielte Tests grün.

## Geprüfte Dateien

- sha256:0b12440b7c79eb0d71cadb53bd6a2f82c20a13d55ac642ce082d14f5c17af6a5  src/belege/cli.py
- sha256:44b30402a5482e7e56c15f6bd2fdae9b31cf276f2c7489c243a20b0f6fdcd166  src/belege/eingang/nachsuche.py

## Prüfbasis

- base: 94699ce1eb5500064fbb848bf3690cf8d8dd9dec
- blob:4bd902fdde8c1aab82b8b586ff56129b9a6a3155  src/belege/cli.py
- blob:6058b838e52d2c9b1e3650e1b5af8ff0ba7fcf43  src/belege/eingang/nachsuche.py
- fp:463eb22d5102be9118f36836ff510a1f92c913198865ff329832896930598452  src/belege/cli.py
- fp:aa3027a4cd2187b636c0c95937e3523db0333fb2e51e6dbebc18174b52750d73  src/belege/eingang/nachsuche.py

## Verdict
**VERIFIED**

Zweite Runde bestätigt: reine Umnummerierung, keine Verhaltensänderung, Tests grün.

## Geprüfte Dateien

- sha256:0b12440b7c79eb0d71cadb53bd6a2f82c20a13d55ac642ce082d14f5c17af6a5  src/belege/cli.py
- sha256:44b30402a5482e7e56c15f6bd2fdae9b31cf276f2c7489c243a20b0f6fdcd166  src/belege/eingang/nachsuche.py

## Prüfbasis

- base: 94699ce1eb5500064fbb848bf3690cf8d8dd9dec
- blob:4bd902fdde8c1aab82b8b586ff56129b9a6a3155  src/belege/cli.py
- blob:6058b838e52d2c9b1e3650e1b5af8ff0ba7fcf43  src/belege/eingang/nachsuche.py
- fp:463eb22d5102be9118f36836ff510a1f92c913198865ff329832896930598452  src/belege/cli.py
- fp:aa3027a4cd2187b636c0c95937e3523db0333fb2e51e6dbebc18174b52750d73  src/belege/eingang/nachsuche.py
