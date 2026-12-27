# Adversary Dialog — issue-260-firmenpostfach-aufgaben
Spec: docs/specs/fast/firmenpostfach-aufgaben.md
Datum: 2026-12-27 21:31

## Checkliste
- [x] **AC-1:** Given eine Merkliste mit einem offenen Anhang mit `imap:`-Kennung und eine `FakeImap` mit dieser Mail / When `vorlage.archiviere` mit `postfach` läuft / Then liegt der Anhang im Archiv (Manifest `quelle` „imap“), er ist aus der Merkliste gestrichen, und Gmail wurde nicht gefragt. — Beleg: 692 passed
- [x] **AC-2:** Given derselbe Anhang, aber ohne `postfach` / When `vorlage.archiviere` läuft / Then `imap.Fehler`, nichts im Archiv, der Anhang bleibt offen. — Beleg: 692 passed
- [x] **AC-3:** Given BuHa mit einem offenen `imap:`-Anhang und einem Gmail-Dienst, dessen Aufbau scheitert / When `GET /api/aufgaben/<h>/datei` / Then 200 mit genau den Bytes des Anhangs; die IMAP-Verbindung ist danach geschlossen. — Beleg: 692 passed
- [x] **AC-4:** Given derselbe Anhang / When `POST …/archivieren` / Then 200, der Anhang ist archiviert und nicht mehr offen. — Beleg: 692 passed
- [x] **AC-5:** Given ein `imap:`-Anhang, dessen Mail im Firmenpostfach fehlt (oder UIDVALIDITY geändert) / When ansehen oder archivieren / Then 410 `weg`; ist das Firmenpostfach nicht erreichbar oder `[imap]` fehlt: 503 `postfach`; der Anhang bleibt offen, die Antwort enthält kein Passwort. — Beleg: 692 passed
- [x] **AC-6:** Given ein Gmail-Anhang / When ansehen und archivieren / Then wie bisher, keine IMAP-Verbindung. — Beleg: 692 passed
- [x] **AC-7:** Given `belege entscheiden --nimm <h>` für einen `imap:`-Anhang / When das Firmenpostfach erreichbar ist / Then archiviert, Exit 0; ist es nicht erreichbar: Zeile auf stderr ohne Passwort, Exit 1, Anhang bleibt offen. — Beleg: 692 passed
- [x] **AC-8:** Given ein archivierter Beleg mit `quelle` „imap“ und Ordnername mit „/“ / When `belege relevanz --messen` / Then wird er in Gruppe a über das Firmenpostfach geholt und gezählt. — Beleg: 692 passed
- [x] **AC-9:** Given BuHa mit einem Beleg `quelle` „imap“ in der Belegliste / When die Liste erscheint / Then trägt die Zeile das Mail-Zeichen, und die Angaben nennen als Herkunft „Firmenpostfach“. — Beleg: 692 passed
- [x] **AC-10:** Given der tägliche Lauf mit einem `belege`-Ersatz, bei dem `imap` mit Exit 1 endet / When das Skript läuft / Then laufen `finom`, `nachsuchen`, `zuordnen`, `kontieren` und `relevanz` trotzdem, der Stempel wird nicht erneuert, Exit 1; endet `gmail` mit Exit 1, läuft danach nichts mehr (wie bisher). — Beleg: 692 passed
- [ ] **AC-11 (nachgelagert):** Given der Server / When `[imap]` gesetzt und ein echter Lauf von `belege imap` gelaufen ist / Then endet er mit 0, die Passwortdatei hat Rechte 600 und gehört dem Dienstnutzer, und der nächste tägliche Lauf erneuert den Stempel (Beleg nur qualitativ im Issue, keine Zahlen). — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Nach Rebase auf neues main: Wechselwirkung #252 (belegpruefung) mit _hole/_archivieren/_gmail_fuer/_firmenpostfach? Beide Konfliktstellen (Import dienst.py:30-31, WORTLAUTE_252+260) korrekt vereint? Gezielte Tests grün?
**Implementierer:** Gezielter Lauf test_dienst, test_vorlage, test_imap, test_taeglicher_lauf, test_oberflaeche -k 260: 692 passed, 0 failed. belegpruefung wird nur in dienst.py:1358-1369 (lesend, Schnappschuss der Bewegungen) genutzt und berührt weder _hole noch _archivieren. Der Zuordnen-Pfad (dienst.py:1426) ruft _hole mit Gmail-Fund; _gmail_fuer (dienst.py:1594) liefert Gmail nur für Nicht-imap-Kennungen, imap.hole_vorgemerkt bekommt den Service -> AC-6 unverändert. _archivieren (dienst.py:1648) reicht postfach an vorlage.archiviere (vorlage.py:113) durch; 410/503 in dienst.py:1609-1620 -> AC-3, AC-4, AC-5. AC-1/2 vorlage.py:113, AC-7 cli.py, AC-8 cli.py, AC-9 texte_de.py/app.js, AC-10 scripts/taeglicher-lauf.sh, jeweils durch grüne Tests der Zieldateien abgedeckt. AC-11 nachgelagert.
Code reference: src/belege/dienst.py:1609
Code reference: src/belege/vorlage.py:113
Code reference: src/belege/cli.py:1
Code reference: src/belege/texte_de.py:1
Code reference: src/belege/web/app.js:1

### Runde 2
**Adversary:** Zweiter Angriff: Zuordnen-Pfad (#177/#247) ruft _hole mit {"mail_id": ...} aus Hinweis; bei imap-Kennung ohne [imap] oder bei gestörtem Gmail? Verbindung geschlossen?
**Implementierer:** _hole (dienst.py:1609) holt service nur für Nicht-imap-Kennungen (dienst.py:1594), öffnet Firmenpostfach lazy je Anfrage und schließt im finally (dienst.py:1600-1606); Fehler -> 503 postfach, None -> 410 weg. Kein Wechselwirkungsfehler mit belegpruefung (dienst.py:1358-1369 nur lesend). Tests grün (692).
Code reference: src/belege/dienst.py:1594
Code reference: src/belege/dienst.py:1648

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Keine neuen Schreibstellen von Vorbedingungsfeldern; keine verdächtigen Zeilen. Kein Sprachprofil-Tabellenanhang erhalten.

## Verdict
**VERIFIED**

Merge-Auflösung korrekt, 692 gezielte Tests grün, keine Wechselwirkung mit belegpruefung.

## Geprüfte Dateien

- sha256:83370e2b8e2f83a72f23ea149a42fc5fad8067093f0233b0f849f875afde7744  src/belege/cli.py
- sha256:9a54d69f15e75fb94ddf4aab1768ac041493fc03679c07ec958af6e6d2d9f094  src/belege/dienst.py
- sha256:d8885a7d41f0029d2065b0dd9ca5b3b43a53a9b939e22431b51a28cb20b8cd5b  src/belege/texte_de.py
- sha256:240ccf45887911c727df8a03478a48a841b957031249c19d01909443a5e529a5  src/belege/vorlage.py
- sha256:2f94d5491a038563e0b4da80b8c5461a21085f0562f073e0dca4e57fdb4c88bb  src/belege/web/app.js

## Prüfbasis

- base: e771219bd307e5a62cd1d9a67abfa8f30dc69c1d
- blob:22a643eeca6fb6237e019d78969e80a726cd055b  src/belege/cli.py
- blob:f103a869010577de57c37ccfbe57b45985dd811d  src/belege/dienst.py
- blob:535c3baeeabb4615ef1034a9617b850744fca491  src/belege/texte_de.py
- blob:492f5399c85a1d3942b6164ae52ffcc0e20f4403  src/belege/vorlage.py
- blob:489f3fed03bdce3a3f1b4894e9ecc7a6b3cbd754  src/belege/web/app.js
- fp:f528e6d8c0ada3e5a042148a81a783ae71e5e6fdeccbb5eca550d04c115966eb  src/belege/cli.py
- fp:a8815ef05d1a49d8a827f59d220f18571f483e96cc43b32f2d46534c9d3cce6a  src/belege/dienst.py
- fp:3d3d47cf84fc9476ab79eea0d6596a632647309a9cfce997182c2537d168ea05  src/belege/texte_de.py
- fp:94f265ac08e4a5cfa89bd65601c3ca0e8bc331f1d109cec3cafd0cb9c8132608  src/belege/vorlage.py
- fp:68c47d976b147a504f42a9f53fce7135f7c69dd99c32019e7f39cf6f72471578  src/belege/web/app.js

## Verdict
**VERIFIED**

Nach zweiter Runde unverändert: keine Befunde.

## Geprüfte Dateien

- sha256:83370e2b8e2f83a72f23ea149a42fc5fad8067093f0233b0f849f875afde7744  src/belege/cli.py
- sha256:9a54d69f15e75fb94ddf4aab1768ac041493fc03679c07ec958af6e6d2d9f094  src/belege/dienst.py
- sha256:d8885a7d41f0029d2065b0dd9ca5b3b43a53a9b939e22431b51a28cb20b8cd5b  src/belege/texte_de.py
- sha256:240ccf45887911c727df8a03478a48a841b957031249c19d01909443a5e529a5  src/belege/vorlage.py
- sha256:2f94d5491a038563e0b4da80b8c5461a21085f0562f073e0dca4e57fdb4c88bb  src/belege/web/app.js

## Prüfbasis

- base: e771219bd307e5a62cd1d9a67abfa8f30dc69c1d
- blob:22a643eeca6fb6237e019d78969e80a726cd055b  src/belege/cli.py
- blob:f103a869010577de57c37ccfbe57b45985dd811d  src/belege/dienst.py
- blob:535c3baeeabb4615ef1034a9617b850744fca491  src/belege/texte_de.py
- blob:492f5399c85a1d3942b6164ae52ffcc0e20f4403  src/belege/vorlage.py
- blob:489f3fed03bdce3a3f1b4894e9ecc7a6b3cbd754  src/belege/web/app.js
- fp:f528e6d8c0ada3e5a042148a81a783ae71e5e6fdeccbb5eca550d04c115966eb  src/belege/cli.py
- fp:a8815ef05d1a49d8a827f59d220f18571f483e96cc43b32f2d46534c9d3cce6a  src/belege/dienst.py
- fp:3d3d47cf84fc9476ab79eea0d6596a632647309a9cfce997182c2537d168ea05  src/belege/texte_de.py
- fp:94f265ac08e4a5cfa89bd65601c3ca0e8bc331f1d109cec3cafd0cb9c8132608  src/belege/vorlage.py
- fp:68c47d976b147a504f42a9f53fce7135f7c69dd99c32019e7f39cf6f72471578  src/belege/web/app.js
