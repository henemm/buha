"""Ein Browser je Lauf und Browserart (#263): Vorrat mit erfundenem Playwright-Ersatz, ohne echten Browser."""
import ast
from pathlib import Path

import pytest

from browser_vorrat import BrowserVorrat, kontexte_schliessen

TESTS = Path(__file__).parent
# Zusammengesetzt, damit diese Datei die gesuchten Aufrufe nicht selbst enthält.
AUFRUFE = ("." + "launch" + "(", "async_playwright" + "(")
FIXTURES = {"browser", "browser_22"}


class _Kontext:
    def __init__(self, browser):
        self._browser = browser

    async def close(self):
        self._browser.contexts.remove(self)


class _Browser:
    def __init__(self, optionen):
        self.optionen = optionen
        self.verbunden = True
        self.contexts = []

    def is_connected(self):
        return self.verbunden

    async def close(self):
        self.verbunden = False

    def kontext_oeffnen(self):
        kontext = _Kontext(self)
        self.contexts.append(kontext)
        return kontext


class _Typ:
    def __init__(self):
        self.gestartet = []

    async def launch(self, **optionen):
        browser = _Browser(optionen)
        self.gestartet.append(browser)
        return browser


class _Playwright:
    def __init__(self):
        self.chromium = _Typ()
        self.webkit = _Typ()


async def test_ac1_je_art_ein_start_und_dasselbe_objekt():
    vorrat = BrowserVorrat(_Playwright())
    chromium = [await vorrat.holen("chromium") for _ in range(3)]
    await vorrat.holen("webkit")
    assert vorrat.starts["chromium"] == 1
    assert vorrat.starts["webkit"] == 1
    assert chromium[0] is chromium[1] is chromium[2]


async def test_ac2_neustart_nur_wenn_nicht_mehr_verbunden():
    vorrat = BrowserVorrat(_Playwright())
    alt = await vorrat.holen("chromium")
    alt.verbunden = False
    neu = await vorrat.holen("chromium")
    assert vorrat.starts["chromium"] == 2
    assert neu is not alt and neu.is_connected()


async def test_ac3_kanal_eigene_art_schliessen_und_unbekannte_art():
    playwright = _Playwright()
    vorrat = BrowserVorrat(playwright)
    kanal = await vorrat.holen("chromium-kanal")
    gewoehnlich = await vorrat.holen("chromium")
    webkit = await vorrat.holen("webkit")
    assert kanal.optionen == {"channel": "chromium"}
    assert gewoehnlich.optionen == {}
    assert kanal is not gewoehnlich and len(playwright.chromium.gestartet) == 2
    assert vorrat.starts == {"chromium": 1, "webkit": 1, "chromium-kanal": 1}
    await vorrat.schliessen()
    assert not any(b.is_connected() for b in (kanal, gewoehnlich, webkit))
    with pytest.raises(ValueError):
        await vorrat.holen("firefox")


async def test_ac7_aufraeumen_schliesst_alle_offenen_kontexte():
    vorrat = BrowserVorrat(_Playwright())
    browser = await vorrat.holen("webkit")
    browser.kontext_oeffnen()
    browser.kontext_oeffnen()
    await kontexte_schliessen(browser)
    assert browser.contexts == []
    assert await vorrat.holen("webkit") is browser


def _verstoesse(name: str, text: str) -> list[str]:
    """Eigene Browserstarts und eigene `browser`-/`browser_22`-Fixtures einer Testdatei."""
    funde = [f"{name}: {muster}" for muster in AUFRUFE if muster in text]
    if name == "conftest.py":
        return funde
    for knoten in ast.walk(ast.parse(text)):
        if (isinstance(knoten, (ast.FunctionDef, ast.AsyncFunctionDef)) and knoten.name in FIXTURES
                and any("fixture" in ast.unparse(d) for d in knoten.decorator_list)):
            funde.append(f"{name}: Fixture {knoten.name}")
    return funde


def test_ac4_waechter_erkennt_eigene_starts_und_fixtures():
    fixture = "@pytest.fixture(params=['chromium'])\nasync def browser(request):\n    yield None\n"
    start = "async def f(p):\n    return await p.webkit" + AUFRUFE[0] + ")\n"
    assert _verstoesse("test_x.py", fixture) == ["test_x.py: Fixture browser"]
    assert _verstoesse("test_x.py", start) == ["test_x.py: " + AUFRUFE[0]]
    assert _verstoesse("conftest.py", fixture) == []


def test_ac4_nur_der_vorrat_startet_browser():
    funde = []
    for pfad in sorted(TESTS.glob("*.py")):
        if pfad.name != "browser_vorrat.py":
            funde += _verstoesse(pfad.name, pfad.read_text(encoding="utf-8"))
    assert funde == []
