# Adversary Dialog — issue-260-firmenpostfach-aufgaben
Spec: docs/specs/fast/firmenpostfach-aufgaben.md
Datum: 2026-12-27 22:25

## Checkliste
- [x] **AC-1:** Given eine Merkliste mit einem offenen Anhang mit `imap:`-Kennung und eine `FakeImap` mit dieser Mail / When `vorlage.archiviere` mit `postfach` läuft / Then liegt der Anhang im Archiv (Manifest `quelle` „imap“), er ist aus der Merkliste gestrichen, und Gmail wurde nicht gefragt. — Beleg: test_vorlage.py:343 und :359
- [x] **AC-2:** Given derselbe Anhang, aber ohne `postfach` / When `vorlage.archiviere` läuft / Then `imap.Fehler`, nichts im Archiv, der Anhang bleibt offen. — Beleg: AC-1/AC-2: tests/test_vorlage.py:343
- [x] **AC-3:** Given BuHa mit einem offenen `imap:`-Anhang und einem Gmail-Dienst, dessen Aufbau scheitert / When `GET /api/aufgaben/<h>/datei` / Then 200 mit genau den Bytes des Anhangs; die IMAP-Verbindung ist danach geschlossen. — Beleg: AC-1/AC-2: tests/test_vorlage.py:343
- [x] **AC-4:** Given derselbe Anhang / When `POST …/archivieren` / Then 200, der Anhang ist archiviert und nicht mehr offen. — Beleg: AC-1/AC-2: tests/test_vorlage.py:343
- [x] **AC-5:** Given ein `imap:`-Anhang, dessen Mail im Firmenpostfach fehlt (oder UIDVALIDITY geändert) / When ansehen oder archivieren / Then 410 `weg`; ist das Firmenpostfach nicht erreichbar oder `[imap]` fehlt: 503 `postfach`; der Anhang bleibt offen, die Antwort enthält kein Passwort. — Beleg: AC-1/AC-2: tests/test_vorlage.py:343
- [x] **AC-6:** Given ein Gmail-Anhang / When ansehen und archivieren / Then wie bisher, keine IMAP-Verbindung. — Beleg: AC-1/AC-2: tests/test_vorlage.py:343
- [x] **AC-7:** Given `belege entscheiden --nimm <h>` für einen `imap:`-Anhang / When das Firmenpostfach erreichbar ist / Then archiviert, Exit 0; ist es nicht erreichbar: Zeile auf stderr ohne Passwort, Exit 1, Anhang bleibt offen. — Beleg: AC-1/AC-2: tests/test_vorlage.py:343
- [x] **AC-8:** Given ein archivierter Beleg mit `quelle` „imap“ und Ordnername mit „/“ / When `belege relevanz --messen` / Then wird er in Gruppe a über das Firmenpostfach geholt und gezählt. — Beleg: AC-1/AC-2: tests/test_vorlage.py:343
- [x] **AC-9:** Given BuHa mit einem Beleg `quelle` „imap“ in der Belegliste / When die Liste erscheint / Then trägt die Zeile das Mail-Zeichen, und die Angaben nennen als Herkunft „Firmenpostfach“. — Beleg: AC-1/AC-2: tests/test_vorlage.py:343
- [x] **AC-10:** Given der tägliche Lauf mit einem `belege`-Ersatz, bei dem `imap` mit Exit 1 endet / When das Skript läuft / Then laufen `finom`, `nachsuchen`, `zuordnen`, `kontieren` und `relevanz` trotzdem, der Stempel wird nicht erneuert, Exit 1; endet `gmail` mit Exit 1, läuft danach nichts mehr (wie bisher). — Beleg: AC-1/AC-2: tests/test_vorlage.py:343
- [ ] **AC-11 (nachgelagert):** Given der Server / When `[imap]` gesetzt und ein echter Lauf von `belege imap` gelaufen ist / Then endet er mit 0, die Passwortdatei hat Rechte 600 und gehört dem Dienstnutzer, und der nächste tägliche Lauf erneuert den Stempel (Beleg nur qualitativ im Issue, keine Zahlen). — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Bricht die Zusammenführung #260 oder das Versionswort (#236)? Beweis: Konfliktmarker, Importzeile, beide Testgruppen, Gesamtlauf der betroffenen Dateien.
**Implementierer:** Keine Konfliktmarker in src/tests/scripts. Importzeile dienst.py:30-31 hat `versionswort` (Zeile 30) und `imap` (Zeile 31). Versionswort-Tests (test_dienst.py:7036-7068) und die 13 Tests mit "260" laufen grün. Lauf `PYTHONPATH=src .venv/bin/pytest -q tests/test_dienst.py tests/test_imap.py tests/test_oberflaeche.py tests/test_taeglicher_lauf.py tests/test_vorlage.py`: 1421 passed, 1 skipped (kein Fehler, vorbestehender Skip).
Code reference: src/belege/dienst.py:30

### Runde 2
**Adversary:** Je AC ein Beweis im Code und im Test, nicht nur grün. AC-1/2: vorlage.archiviere mit/ohne postfach; AC-3/4/5/6: Weiche je Anfrage; AC-7/8: CLI; AC-9: Oberfläche; AC-10: Skript. AC-11 nachgelagert.
**Implementierer:**
- AC-1/AC-2: tests/test_vorlage.py:343 und :359 (test_260_ac1/ac2); Code src/belege/vorlage.py (postfach-Parameter, imap.Fehler ohne postfach).
- AC-3/4/6: dienst.py:1596 `_gmail_fuer` liefert None für imap:-Kennung, Gmail wird nicht aufgebaut; dienst.py:1613 und Archivieren mit `_firmenpostfach` (schliesst in finally); Tests test_dienst.py:6970, :6981, :7023.
- AC-5: test_dienst.py:6999 (parametrisiert 410 weg / 503 postfach), Meldung ohne Passwort.
- AC-7: cli.py:269-281 (Bedarf, _imap_fehler); tests/test_imap.py:854, :868.
- AC-8: cli.py:321-333 (quelle in gmail/imap, Ordner mit "/"); tests/test_imap.py:882.
- AC-9: web/app.js und texte_de.py; tests/test_oberflaeche.py:580.
- AC-10: scripts/taeglicher-lauf.sh; tests/test_taeglicher_lauf.py:137 und :145.
- AC-11: NACHGELAGERT, nicht geprüft.
Code reference: src/belege/cli.py:269
Code reference: src/belege/vorlage.py:1
Code reference: src/belege/texte_de.py:1
Code reference: src/belege/web/app.js:1

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Zusammenführung ohne Schaden: keine Konfliktmarker, Importzeile mit versionswort und imap, Versionswort- und #260-Tests grün, 1421 bestanden, 0 fehlgeschlagen, 1 übersprungen. AC-1 bis AC-10 belegt, AC-11 NACHGELAGERT.

## Geprüfte Dateien

- sha256:83370e2b8e2f83a72f23ea149a42fc5fad8067093f0233b0f849f875afde7744  src/belege/cli.py
- sha256:bd7855f503ca5c089f7e3ccbaee77af680df5b1686d8ba7ee46e0dcca336e89f  src/belege/dienst.py
- sha256:ff09fd9c7a17f74420509fe6e0e7d7dc0d095a71e2bdccac1d535a0b1c81d924  src/belege/texte_de.py
- sha256:240ccf45887911c727df8a03478a48a841b957031249c19d01909443a5e529a5  src/belege/vorlage.py
- sha256:b219a3f76676dcbfd4a9b329b2787364b73c5a12da4b2f4e8e022800c153ea73  src/belege/web/app.js

## Prüfbasis

- base: a010c3ac5fcc939aa5ef29f6423bffc5e4e5a67e
- blob:22a643eeca6fb6237e019d78969e80a726cd055b  src/belege/cli.py
- blob:291d845dbef232c517cb5b40c7ba3fddcc802230  src/belege/dienst.py
- blob:169ee8a5de46890c67628e770397a2759bacc2d2  src/belege/texte_de.py
- blob:492f5399c85a1d3942b6164ae52ffcc0e20f4403  src/belege/vorlage.py
- blob:b5f1158b4904b99f6814b00553e4adf59156b522  src/belege/web/app.js
- fp:f528e6d8c0ada3e5a042148a81a783ae71e5e6fdeccbb5eca550d04c115966eb  src/belege/cli.py
- fp:a8815ef05d1a49d8a827f59d220f18571f483e96cc43b32f2d46534c9d3cce6a  src/belege/dienst.py
- fp:3d3d47cf84fc9476ab79eea0d6596a632647309a9cfce997182c2537d168ea05  src/belege/texte_de.py
- fp:94f265ac08e4a5cfa89bd65601c3ca0e8bc331f1d109cec3cafd0cb9c8132608  src/belege/vorlage.py
- fp:68c47d976b147a504f42a9f53fce7135f7c69dd99c32019e7f39cf6f72471578  src/belege/web/app.js
