"""Ein Browser je Testlauf und Browserart (#263, henemm-infra#1019): jeder Browserstart belastet die Bildschirmsteuerung.

Die einzige Stelle in `tests/`, die Playwright startet und Browser öffnet; der Wächter in `test_browser_vorrat.py`
prüft das. Die Tests bekommen den Browser über die Fixtures `browser` und `browser_22` aus `conftest.py`.
"""

# Art → (Browsertyp von Playwright, Startoptionen). „chromium-kanal“: neuer Kopflos-Modus, nur der zeigt PDFs
# eingebettet an (Prüfansicht #22).
ARTEN = {
    "chromium": ("chromium", {}),
    "webkit": ("webkit", {}),
    "chromium-kanal": ("chromium", {"channel": "chromium"}),
}


def playwright_starten():
    """Playwright für den ganzen Lauf (Kontextmanager); erst hier importiert, damit Tests ohne Playwright laufen."""
    from playwright.async_api import async_playwright

    return async_playwright()


class BrowserVorrat:
    """Startet je Art beim ersten Bedarf einen Browser und liefert ihn danach immer wieder."""

    def __init__(self, playwright):
        self._playwright = playwright
        self._browser = {}
        self.starts = {art: 0 for art in ARTEN}

    async def holen(self, art: str):
        if art not in ARTEN:
            raise ValueError(f"Unbekannte Browserart: {art}")
        browser = self._browser.get(art)
        if browser is None or not browser.is_connected():
            typ, optionen = ARTEN[art]
            browser = await getattr(self._playwright, typ).launch(**optionen)
            self._browser[art] = browser
            self.starts[art] += 1
        return browser

    async def schliessen(self):
        for browser in self._browser.values():
            if browser.is_connected():
                await browser.close()
        self._browser.clear()


async def kontexte_schliessen(browser):
    """Nach jedem Test: alle noch offenen Kontexte schließen (auch die von `browser.new_page()`)."""
    for kontext in list(browser.contexts):
        await kontext.close()
