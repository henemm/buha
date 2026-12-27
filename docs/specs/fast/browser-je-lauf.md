# Mini-Spec: Ein Browser je Lauf und Browserart (#263)

Anlass: henemm-infra#1019. Jeder Browserstart hinterlässt am MacBook Last bei der Bildschirmsteuerung (WindowServer); heute startet jeder Browser-Test seinen eigenen Browser. Nur Testcode, kein App-Code.

## Ziel

Je Testlauf und Browserart startet genau ein Browser. Jeder Test bekommt denselben Browser und öffnet darin nur frische Kontexte (Fenster mit eigenem Speicher), die nach dem Test geschlossen werden. Verhalten und Zahl der Browser-Tests bleiben gleich.

## Scope

- `tests/browser_vorrat.py` (neu): Klasse `BrowserVorrat(playwright)` mit `async holen(art)` und `async schliessen()`; Arten `chromium`, `webkit`, `chromium-kanal` (Chromium mit `channel="chromium"`, nur für die Prüfansicht #22, die PDFs eingebettet zeigt). Startet je Art beim ersten Bedarf einmal, neu nur, wenn der Browser nicht mehr verbunden ist (`is_connected()` falsch); zählt die Starts je Art in `starts`.
- `tests/conftest.py`: Session-Fixture `_browser_vorrat` (ein `async_playwright()` für den ganzen Lauf, Playwright erst in der Fixture importiert, fehlt es: Test übersprungen wie heute über `importorskip`). Function-Fixtures `browser` (params `chromium`, `webkit`) und `browser_22` (params `chromium`→`chromium-kanal`, `webkit`) liefern den Browser aus dem Vorrat und schließen nach dem Test alle noch offenen Kontexte des Browsers (auch die von `browser.new_page()`). `pytest_terminal_summary` schreibt eine Zeile `Browserstarts: chromium=…, webkit=…, chromium-kanal=…` (nur, wenn gestartet wurde).
- `pyproject.toml`: `asyncio_default_fixture_loop_scope = "session"` und `asyncio_default_test_loop_scope = "session"`: eine Ereignisschleife für alle Tests und async-Fixtures, sonst hinge der Session-Browser an einer fremden Schleife (`aiohttp_server` aus pytest-aiohttp folgt der Vorgabe).
- `tests/test_oberflaeche.py`, `tests/test_anmeldeseite.py`, `tests/test_rueckweg.py`, `tests/test_viewport.py`: eigene `browser`- und `browser_22`-Fixtures und deren `async_playwright`-Import entfallen; `importorskip("playwright")` bleibt.
- `tests/test_browser_vorrat.py` (neu, ohne echten Browser, läuft auch am MacBook): Vorrat mit erfundenem Playwright-Ersatz, dazu der Wächter.
- Nicht dabei: Browser-Tests am MacBook wieder einschalten (erst nach der Nachmessung durch rennwienix/t5h), pytest-xdist, Änderungen an App-Code oder an den Testinhalten.
- Verworfen: Chromium immer mit `channel="chromium"` (nur zwei Starts), weil sich damit das Verhalten aller übrigen Chromium-Tests ändern könnte.

## Acceptance Criteria

- **AC-1:** Given ein Vorrat mit erfundenem Playwright-Ersatz / When `holen("chromium")` dreimal und `holen("webkit")` einmal aufgerufen wird / Then ist `starts` = chromium 1, webkit 1, und alle drei Chromium-Aufrufe liefern dasselbe Browser-Objekt.
- **AC-2:** Given ein Vorrat, dessen Chromium nicht mehr verbunden ist / When `holen("chromium")` erneut aufgerufen wird / Then startet genau ein neuer Chromium (`starts` chromium 2) und der neue wird geliefert.
- **AC-3:** Given der Vorrat / When `holen("chromium-kanal")` aufgerufen wird / Then startet Chromium mit `channel="chromium"` als eigene Art, getrennt vom gewöhnlichen Chromium; `schliessen()` schließt alle gestarteten Browser; eine unbekannte Art führt zu ValueError.
- **AC-4:** Given die Testdateien unter `tests/` / When der Wächter-Test sie durchsucht / Then ruft außer `tests/browser_vorrat.py` keine Datei `.launch(` oder `async_playwright(` auf; eine eigene Fixture `browser` oder `browser_22` außerhalb von `tests/conftest.py` lässt ihn ebenfalls fehlschlagen.
- **AC-5:** Given ein voller Lauf mit Browser-Tests (CI, iMac) / When er endet / Then zeigt die Abschlusszeile `Browserstarts: chromium=1, webkit=1, chromium-kanal=1`, also ein Start je Browserart statt einer je Test.
- **AC-6:** Given der Stand vor der Änderung und danach / When die Browser-Tests in der CI und am iMac laufen / Then sind dieselbe Zahl Tests gesammelt und bestanden, keiner übersprungen oder fehlgeschlagen; Nicht-Browser-Tests (Testbefehl mit Ignore-Liste) vorher und nachher gleich viele bestanden.
- **AC-7:** Given ein Test, der Kontexte oder Seiten offen lässt / When der nächste Test denselben Browser bekommt / Then hat der Browser zu Testbeginn keine offenen Kontexte mehr (geprüft im Vorrat-Test mit dem Ersatz: die Fixture-Aufräumfunktion schließt alle Kontexte).

## Was darf sich nicht ändern

- Inhalt und Zahl aller Tests, Chromium und WebKit für jeden Browser-Test, der Kopflos-Kanal nur für die Prüfansicht (#22).
- Die vorübergehende Ignore-Liste im Testbefehl (`openspec.yaml`) bleibt, bis die Nachmessung die Freigabe gibt; am MacBook laufen keine Browser-Tests.
- App-Code unverändert.

## Test Plan

- `tests/test_browser_vorrat.py`: AC-1, AC-2, AC-3, AC-4, AC-7 (zuerst rot, dann grün), läuft am MacBook.
- Nicht-Browser-Tests am MacBook mit dem Testbefehl vorher/nachher (AC-6, Teil Schleifenvorgabe).
- Browser-Tests vorher/nachher am iMac in einer Wegwerf-Arbeitskopie und in der CI mit Zählung (AC-5, AC-6); Belege ins Issue.

## Definition of Done

- Alle AC belegt, CI grün mit der Zählzeile, im Hauptstand; danach Meldung an rennwienix/t5h zum Nachmessen (henemm-infra#1019). Das Zurücknehmen der Ignore-Liste folgt nach deren Freigabe; Issue #263 bleibt bis dahin offen.
