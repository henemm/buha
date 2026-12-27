# Adversary Dialog — browser-je-lauf
Spec: docs/specs/fast/browser-je-lauf.md
Datum: 2026-12-27 19:42

## Checkliste
- [x] **AC-1:** Given ein Vorrat mit erfundenem Playwright-Ersatz / When `holen("chromium")` dreimal und `holen("webkit")` einmal aufgerufen wird / Then ist `starts` = chromium 1, webkit 1, und alle drei Chromium-Aufrufe liefern dasselbe Browser-Objekt. — Beleg: Browserstarts: chromium=1
- [x] **AC-2:** Given ein Vorrat, dessen Chromium nicht mehr verbunden ist / When `holen("chromium")` erneut aufgerufen wird / Then startet genau ein neuer Chromium (`starts` chromium 2) und der neue wird geliefert. — Beleg: Browserstarts: chromium=1
- [x] **AC-3:** Given der Vorrat / When `holen("chromium-kanal")` aufgerufen wird / Then startet Chromium mit `channel="chromium"` als eigene Art, getrennt vom gewöhnlichen Chromium; `schliessen()` schließt alle gestarteten Browser; eine unbekannte Art führt zu ValueError. — Beleg: Browserstarts: chromium=1
- [x] **AC-4:** Given die Testdateien unter `tests/` / When der Wächter-Test sie durchsucht / Then ruft außer `tests/browser_vorrat.py` keine Datei `.launch(` oder `async_playwright(` auf; eine eigene Fixture `browser` oder `browser_22` außerhalb von `tests/conftest.py` lässt ihn ebenfalls fehlschlagen. — Beleg: Browserstarts: chromium=1
- [x] **AC-5:** Given ein voller Lauf mit Browser-Tests (CI, iMac) / When er endet / Then zeigt die Abschlusszeile `Browserstarts: chromium=1, webkit=1, chromium-kanal=1`, also ein Start je Browserart statt einer je Test. — Beleg: Browserstarts: chromium=1
- [x] **AC-6:** Given der Stand vor der Änderung und danach / When die Browser-Tests in der CI und am iMac laufen / Then sind dieselbe Zahl Tests gesammelt und bestanden, keiner übersprungen oder fehlgeschlagen; Nicht-Browser-Tests (Testbefehl mit Ignore-Liste) vorher und nachher gleich viele bestanden. — Beleg: Browserstarts: chromium=1
- [x] **AC-7:** Given ein Test, der Kontexte oder Seiten offen lässt / When der nächste Test denselben Browser bekommt / Then hat der Browser zu Testbeginn keine offenen Kontexte mehr (geprüft im Vorrat-Test mit dem Ersatz: die Fixture-Aufräumfunktion schließt alle Kontexte). — Beleg: Browserstarts: chromium=1

## Dialog

### Runde 1
**Adversary:** AC-1/2/3/4/7 und Mutationsproben. Test-Datei tests/test_browser_vorrat.py lief: 6 passed. Mutationen in Scratch-Kopie: (m1) is_connected-Pruefung entfernt -> test_ac2 rot; (m2) channel entfernt -> test_ac3 rot; (m3) kontexte_schliessen leer -> test_ac7 rot. Die Tests sind also wirksam.
**Implementierer:** Vorrat startet je Art einmal, Neustart nur bei is_connected()==False, ValueError bei unbekannter Art, schliessen() schliesst alle.
Code reference: tests/browser_vorrat.py:33
Code reference: tests/test_browser_vorrat.py:62

AC-4 Waechter-Umgehung (Scratch-Probe): `l = p.chromium.launch; l()` , `from playwright.async_api import async_playwright as ap`, und `@pytest_asyncio.fixture(name="browser")` werden NICHT erkannt (6 passed). Spec verlangt nur die woertlichen Muster `.launch(`/`async_playwright(` und Fixture-Funktionsnamen; daher LOW, Spec-Klarstellung. Unterordner von tests/ werden nicht durchsucht (glob *.py), derzeit keine vorhanden.

### Runde 2
**Adversary:** AC-5/AC-6/Nicht-aendern. CI-Lauf Tests auf PR (52152668344, Commit f2b9aef): success, Schlusszeile `Browserstarts: chromium=1, webkit=1, chromium-kanal=1`, `3255 passed, 4 skipped`. Vorher main 476da48 (52151781673): `3249 passed, 4 skipped` -> genau +6 (neue Vorrat-Tests), Skips gleich, 0 failed; Laufzeit 15:16 -> 7:12. Fruehere Basis a19df60: 3246 passed, 4 skipped (davor kamen Tests aus #246 dazu, konsistent).
MacBook: Nicht-Browser-Suite mit 4 --ignore: 2494 passed, 2 skipped; Sammlung am Vorgaengerstand (git archive HEAD~1 in Scratch) 2490 -> +6. Browser-Dateien: 763 gesammelt vorher und nachher, sortierte Test-IDs identisch (diff leer). openspec.yaml und App-Code im Commit unveraendert (git show --stat). Ignore-Liste noch in test_command. Schleife: pyproject session-Scope; aiohttp_server-Tests der Nicht-Browser-Suite gruen unter Session-Schleife. Browser/Kanal: browser_22 ordnet chromium->chromium-kanal, nur dort; browser immer chromium/webkit.
**Implementierer:** conftest.py Fixtures, yield dann kontexte_schliessen (laeuft auch nach fehlgeschlagenem Test).
Code reference: tests/conftest.py:252
Code reference: tests/conftest.py:264
Code reference: tests/conftest.py:277

Restrisiko (nicht pruefbar ohne echten Browser): kontexte_schliessen bei abgestuerztem Browser koennte in Playwright einen Fehler im Teardown ausloesen (Kontext.close auf getrennter Verbindung); Folge hoechstens ein Teardown-Fehler dieses einen Tests, der naechste holen() startet neu. LOW, Hinweis.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Keine Tabelle angehaengt; Aenderung nur Testcode, schreibt keine Produktionsfelder. Kein Sprachprofil konfiguriert (precondition_origins.default_lang).

## Verdict
**VERIFIED**

Alle AC belegt (CI: 1/1/1 Browserstarts, 3249 -> 3255 = +6, Skips gleich; lokal Tests/Mutationen). Nur LOW-Hinweise: Waechter umgehbar durch andere Schreibweise, Teardown bei abgestuerztem Browser.

## Geprüfte Dateien

- sha256:e740e4cdbec7e888c3f1b01227b3d9358649442ae88b0431d64bb353a55917e2  tests/browser_vorrat.py
- sha256:dd4ba705000853fb7df7e7682eca2ce5c45cdb474617026d50ce461804e7ad39  tests/conftest.py
- sha256:767c56775f161c513431678699e5603ff600d5d633c306c6a648e0b4f43cc60a  tests/test_browser_vorrat.py

## Prüfbasis

- base: 476da480f63d74a656c37b95ad9353cf5c207b7b
- blob:74e674fa23d76ab54888c467efa9b5ea0cbbdb8d  tests/browser_vorrat.py
- blob:533648d091f5b2deafa2c5bf2af914c415293cc6  tests/conftest.py
- blob:a7b00daf788889c5ff8beaa7b9b32c220a1def73  tests/test_browser_vorrat.py
- fp:002f1c623cc682bc7f667b894af47a0e3ee3959fec61fc191d92e97f28df4273  tests/browser_vorrat.py
- fp:59fb76da78660bb1b107d73022cc848af2be8a8586b3e5082bb3e5a8e641d2aa  tests/conftest.py
- fp:3b58ad5d670bb56ed17bc4cf0c2d18709b61f09ab2cd262f0c795a170019f517  tests/test_browser_vorrat.py
