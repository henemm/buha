# Adversary Dialog — claude-beleg-recherche
Spec: docs/specs/eingang/beleg-recherche.md
Datum: 2026-12-26 22:19

## Checkliste
- [x] **AC-1:** Given eine erfundene offene Zahlung („Musterhandel GmbH“, 119,00 EUR, Zweck „RE-2026-0042“), eine Mail mit passender Rechnung und ein gemocktes `claude -p` mit Einschätzung 90 / When `belege recherche` läuft / Then steht in `recherche` genau eine Zeile `ausgang=fund` mit Quelle, Mail-Kennung, Begründung und `sicherheit=min(90, Deckel)`. — Beleg: Gesamtlauf qa_gate --run: 2518 passed
- [x] **AC-2:** Given derselbe Fall, aber die Rechnung weist 99,00 EUR aus / When die Recherche läuft / Then ist der Deckel höchstens 39 und die gespeicherte Sicherheit nie größer als 39, auch wenn das Modell 95 meldet. — Beleg: Gesamtlauf qa_gate --run: 2518 passed
- [x] **AC-3:** Given das Modell nennt Kandidat 7, vorgelegt wurden nur Kandidat 1 bis 3 / When die Antwort geprüft wird / Then gilt das als Fehler, es wird keine Zeile geschrieben und der Lauf macht mit der nächsten Zahlung weiter. — Beleg: Gesamtlauf qa_gate --run: 2518 passed
- [x] **AC-4:** Given kein Kandidat für eine Zahlung an einen bekannten Zahlungsdienst (erfundener „Beispielpay“) / When die Recherche läuft / Then entsteht eine Zeile `nicht_gefunden` mit nächstem Schritt „im Portal abrufen“ und `claude` wird nicht aufgerufen. — Beleg: Gesamtlauf qa_gate --run: 2518 passed
- [x] **AC-5:** Given eine Zahlung ohne Kandidaten und ohne bekannten Zahlungsdienst / When die Recherche läuft / Then ist der nächste Schritt „beim Lieferanten anfordern“ und es gibt keinen Modellaufruf. — Beleg: Gesamtlauf qa_gate --run: 2518 passed
- [x] **AC-6:** Given dieselbe Zahlung mit unveränderter Kandidatenmenge, für die schon eine Zeile existiert / When `belege recherche` ein zweites Mal läuft / Then fragt es das Modell nicht erneut und fügt keine zweite Zeile ein; kommt eine neue Mail als Kandidat hinzu, wird neu gefragt. — Beleg: Gesamtlauf qa_gate --run: 2518 passed
- [x] **AC-7:** Given das Modell liefert kein JSON, fehlende Felder, eine Einschätzung 140, überschreitet die Zeitgrenze, endet mit Exit-Code 1 oder `claude` fehlt / When die Recherche läuft / Then wird keine Zeile geschrieben, der Lauf bricht nicht ab und der Befehl endet mit Exit-Code 0. — Beleg: Gesamtlauf qa_gate --run: 2518 passed
- [x] **AC-8:** Given 25 offene erfundene Ausgaben-Zahlungen und `max_je_lauf = 20` / When `belege recherche` läuft / Then werden höchstens die 20 neuesten bearbeitet und die übrigen fünf bleiben ohne Zeile. — Beleg: Gesamtlauf qa_gate --run: 2518 passed
- [x] **AC-9:** Given erfundene Eingänge (positive Beträge) unter den offenen Zahlungen / When die Recherche läuft / Then werden sie nicht bearbeitet und es entsteht keine Zeile für sie. — Beleg: Gesamtlauf qa_gate --run: 2518 passed
- [x] **AC-10:** Given `schwelle_sicher` und `schwelle_mittel` sind leer und der Fund hat Sicherheit 85 / When die Zeile gespeichert wird / Then ist `stufe` weder „sicher“ noch „mittel“; sind `schwelle_mittel = 60` und `schwelle_sicher = 90` gesetzt, ergibt 85 die Stufe „mittel“. — Beleg: Gesamtlauf qa_gate --run: 2518 passed
- [x] **AC-11:** Given der Aufruf des Modells wird gebaut / When die Argumente geprüft werden / Then enthalten sie `-p`, `--output-format json`, `--allowedTools Read` und `--no-session-persistence`, kein Shell-Werkzeug, die Umgebung enthält keinen API-Schlüssel, und der Wegwerf-Ordner ist danach gelöscht. — Beleg: Gesamtlauf qa_gate --run: 2518 passed
- [x] **AC-12:** Given ein Lauf mit Fehlerfällen und erfundenem Absender „Muster Versand“ im Mailtext / When Ausgabe und Protokoll geprüft werden / Then enthalten sie weder Absender noch Betreff, Dateiname, Betrag oder Gegenpartei, nur Art und Zahl. — Beleg: Gesamtlauf qa_gate --run: 2518 passed
- [x] **AC-13:** Given `[recherche] aktiv` fehlt oder ist `false` / When `belege recherche` läuft / Then wird weder `claude` aufgerufen noch Gmail abgefragt, noch eine Zeile geschrieben, und die Ausgabe nennt die Abschaltung. — Beleg: Gesamtlauf qa_gate --run: 2518 passed
- [x] **AC-14:** Given ein Lauf mit Funden und `nicht_gefunden`-Zeilen / When danach `zuordnung`, `ohne_beleg`, `beleg_angaben`, das Archiv und die Merkliste verglichen werden / Then sind sie byte-gleich unverändert; nur `recherche` hat neue Zeilen. — Beleg: Gesamtlauf qa_gate --run: 2518 passed
- [x] **AC-15:** Given `gmail.py` mit der neuen Suche je Zahlung und ein `FakeGmail` mit drei Mails (Treffer nach Name, nach Betrag, ohne Bezug) / When die Kandidaten für eine erfundene Zahlung gesammelt werden / Then enthalten sie die beiden Treffer, nicht die dritte Mail, und es ruft kein Test das echte Gmail auf. — Beleg: Gesamtlauf qa_gate --run: 2518 passed
- [x] **AC-16:** Given `docs/adr/0025-belegrecherche-durch-claude.md` ist angelegt / When `docs/adr/README.md` geprüft wird / Then enthält die Tabelle die Zeile für ADR-0025 mit Status und Verweis auf ADR-0023. — Beleg: Gesamtlauf qa_gate --run: 2518 passed
- [x] **AC-17:** Given eine erfundene Mail von „Beispielfunk“ ohne Anhang, deren Text nur „Ihre Rechnung: https://rechnung.example.test/abc“ enthält, und das Modell wählt sie als Kandidaten / When die Zeile gespeichert wird / Then ist `ausgang=fund`, `teil_id="mail"`, `naechster_schritt="Rechnung über den Link abrufen"`, der Link steht in keinem Feld und es gab keinen Netzaufruf. — Beleg: Gesamtlauf qa_gate --run: 2518 passed

## Dialog

### Runde 1
**Adversary:** Importkonflikt/Namenskollision in cli.py durch recherche neben nachsuche? Unterbefehl lauffaehig? Tests des Hauptstands noch gruen?
**Implementierer:** cli.py:17 importiert recherche, :18 nachsuche aus .eingang (verschiedene Module, kein lokaler Name recherche). belege recherche --help und nachsuchen --help laufen (PYTHONPATH=src). test_recherche, test_nachsuche, test_gmail, test_cli: 134 passed. Gesamtlauf qa_gate --run: 2518 passed, 3 skipped (Bestand).
Code reference: src/belege/cli.py:17
Code reference: src/belege/cli.py:240

### Runde 2
**Adversary:** AC-1..AC-14, AC-17 je Beweis; AC-13 Abschaltung; AC-15 Gmail; AC-16 mit 0029; geschuetzte Dateien gegenueber origin/main.
**Implementierer:** Tests test_ac1 bis test_ac14 und test_ac17 gruen (AC-7 mit 8 Faellen, AC-12 mit 3, AC-13 fehlt/false). cmd_recherche gibt bei recherche_aktiv=false die Abschaltung aus, vor gmail.verbinde (cli.py:242-244). AC-15 in tests/test_gmail.py gruen. AC-16: docs/adr/README.md enthaelt Zeile 0029 mit Verweis auf ADR-0023; Datei 0029 existiert; Spec-Changelog stellt 0025=0029 klar; 0025-Datei des Hauptstands unberuehrt. git diff origin/main --stat fuer zuordnung.py, dienst.py, web, scripts/taeglicher-lauf.sh leer (e256ff6).
Code reference: src/belege/recherche.py:1
Code reference: src/belege/config.py:1
Code reference: src/belege/eingang/gmail.py:1

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (precondition_origins.default_lang)

## Verdict
**VERIFIED**

Rebase sauber: Import kollisionsfrei, Unterbefehl neben nachsuchen lauffaehig, 2518 Tests gruen, ADR-0029 korrekt, geschuetzte Dateien unveraendert.

## Geprüfte Dateien

- sha256:92a634e8df8bd117182333276412ed2718b53658aa2864d1318ff149df5a0b22  src/belege/cli.py
- sha256:2c4fdc90cac3b405347d0c3f87125c75b637ba19a3817c0f9543f1a0cf473867  src/belege/config.py
- sha256:2df6838df158205f62aa7b83ee32f909f0682e2517f6e8de038d54b9368bf2a0  src/belege/eingang/gmail.py
- sha256:5731089971d8d42bf4577c2fc9e78c5eedd2be22857b6d17eab25cbbdc2e9509  src/belege/recherche.py

## Prüfbasis

- base: e256ff69545b5ff7d8d589d11307b1d80425cd70
- blob:474191228f90ed4ca1e965b8c61cff944b976688  src/belege/cli.py
- blob:5c00ce5c7f2161c89ed19547c727e6b03e7b1440  src/belege/config.py
- blob:2f04e210b843b8756bfa5c23fb57a132ea124214  src/belege/eingang/gmail.py
- blob:21ed4edf4a3d960b3b614b299d0708a433ae2b41  src/belege/recherche.py
- fp:0dcef46dbc811a1464d9efa56d2e804d68ebb7db62e579297e1e1f6605531849  src/belege/cli.py
- fp:1a7fc4076544731e8b819f0bf4bc746692a0d19d99ef80afc93ec1b40e4e79b6  src/belege/config.py
- fp:fb5e6d8cf5a81549b5252ebac4d740c72f461881c906e4677c86a0c1988bde53  src/belege/eingang/gmail.py
- fp:8ab0f707cc48d96663e94408c84b5c9c6d8a10b859734d96639dff9eb712582b  src/belege/recherche.py

## Geprüfte Dateien

- sha256:92a634e8df8bd117182333276412ed2718b53658aa2864d1318ff149df5a0b22  src/belege/cli.py
- sha256:2c4fdc90cac3b405347d0c3f87125c75b637ba19a3817c0f9543f1a0cf473867  src/belege/config.py
- sha256:2df6838df158205f62aa7b83ee32f909f0682e2517f6e8de038d54b9368bf2a0  src/belege/eingang/gmail.py
- sha256:5731089971d8d42bf4577c2fc9e78c5eedd2be22857b6d17eab25cbbdc2e9509  src/belege/recherche.py

## Prüfbasis

- base: e256ff69545b5ff7d8d589d11307b1d80425cd70
- blob:474191228f90ed4ca1e965b8c61cff944b976688  src/belege/cli.py
- blob:5c00ce5c7f2161c89ed19547c727e6b03e7b1440  src/belege/config.py
- blob:2f04e210b843b8756bfa5c23fb57a132ea124214  src/belege/eingang/gmail.py
- blob:21ed4edf4a3d960b3b614b299d0708a433ae2b41  src/belege/recherche.py
- fp:0dcef46dbc811a1464d9efa56d2e804d68ebb7db62e579297e1e1f6605531849  src/belege/cli.py
- fp:1a7fc4076544731e8b819f0bf4bc746692a0d19d99ef80afc93ec1b40e4e79b6  src/belege/config.py
- fp:fb5e6d8cf5a81549b5252ebac4d740c72f461881c906e4677c86a0c1988bde53  src/belege/eingang/gmail.py
- fp:8ab0f707cc48d96663e94408c84b5c9c6d8a10b859734d96639dff9eb712582b  src/belege/recherche.py
