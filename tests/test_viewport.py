"""#242: Die größte gesehene Höhe wird gemerkt (Muster aus kotoba_line, ADR-0033), Überrollen ist aus.

Echter Browser (Chromium und WebKit), Handy-Breite. Die Seite ist die Anmeldeseite; sie lädt dasselbe app.js.
"""
import pytest

pytest.importorskip("playwright")
from playwright.async_api import async_playwright  # noqa: E402

from belege import dienst  # noqa: E402

HANDY = (390, 844)


@pytest.fixture(params=["chromium", "webkit"])
async def browser(request):
    async with async_playwright() as p:
        b = await getattr(p, request.param).launch()
        yield b
        await b.close()


@pytest.fixture
async def seite(aiohttp_server, aiohttp_unused_port, browser, buha):
    port = aiohttp_unused_port()
    server = await aiohttp_server(dienst.app_bauen(buha.einstellungen(port), jetzt=buha.uhr), port=port)
    k = await browser.new_context(viewport={"width": HANDY[0], "height": HANDY[1]}, locale="de-DE",
                                  service_workers="block")
    s = await k.new_page()
    await s.goto(f"http://{server.host}:{server.port}/")
    yield s
    await k.close()


HOEHE = "document.documentElement.style.getPropertyValue('--viewport-h')"


async def test_hoechste_hoehe_bleibt_stehen_wenn_ios_eine_zu_kleine_meldet(seite):
    assert await seite.evaluate(HOEHE) == "844px"
    await seite.set_viewport_size({"width": HANDY[0], "height": 783})  # iOS meldet kurz die Layout-Höhe
    await seite.wait_for_function("window.innerHeight === 783")
    assert await seite.evaluate(HOEHE) == "844px"


async def test_andere_breite_zaehlt_neu_und_hoehere_hoehe_gewinnt(seite):
    await seite.set_viewport_size({"width": 844, "height": 390})  # Querformat ist wirklich niedriger
    await seite.wait_for_function(f"() => {HOEHE} === '390px'")
    assert await seite.evaluate(HOEHE) == "390px"
    await seite.set_viewport_size({"width": HANDY[0], "height": 900})
    await seite.wait_for_function(f"() => {HOEHE} === '900px'")
    assert await seite.evaluate(HOEHE) == "900px"


async def test_seite_fuellt_mindestens_die_gemerkte_hoehe_und_ueberrollt_nicht(seite):
    await seite.set_viewport_size({"width": HANDY[0], "height": 700})
    await seite.wait_for_function("window.innerHeight === 700")
    assert await seite.evaluate("document.body.getBoundingClientRect().height") >= 844
    assert await seite.evaluate("getComputedStyle(document.documentElement).overscrollBehaviorY") == "none"
