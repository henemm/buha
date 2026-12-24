"""#66: Rücksprung der Web-App nach der Anmeldung zur Zustimmungsseite (Playwright, Chromium und WebKit).

Jeder Test beginnt in einem frischen Browser-Kontext und bedient die Ansicht wie der Nutzer; den Code liest er aus der
Mail-Datei (BUHA_MAIL_DATEI). Desktop-Breite nach ADR 0004. Alle Clients, Adressen und Werte sind erfunden.
"""
from urllib.parse import quote, urlencode

import pytest

pytest.importorskip("playwright")
from playwright.async_api import async_playwright, expect  # noqa: E402

from belege import dienst  # noqa: E402
from conftest import ADRESSE, CLAUDE_RUECKSPRUNG, code_aus, pkce  # noqa: E402

DESKTOP = (1280, 800)
SCHLUESSEL = "buha.rueckweg"
GESPEICHERT = f"sessionStorage.getItem('{SCHLUESSEL}')"
WER = "claude.ai möchte auf BuHa zugreifen."


@pytest.fixture(params=["chromium", "webkit"])
async def browser(request):
    async with async_playwright() as p:
        b = await getattr(p, request.param).launch()
        yield b
        await b.close()


class Buehne:
    """Dienst mit eigenen Einstellungen und der Uhr aus buha.uhr; ein erfundener Client ist schon angemeldet."""

    def __init__(self, browser, buha, server):
        self.browser, self.buha, self.server = browser, buha, server
        self.adresse = f"http://{server.host}:{server.port}"
        self.kontexte = []
        self.client_id = server.app[dienst.OAUTH].registrieren({"redirect_uris": [CLAUDE_RUECKSPRUNG]})["client_id"]

    async def kontext(self):
        k = await self.browser.new_context(viewport={"width": DESKTOP[0], "height": DESKTOP[1]}, locale="de-DE",
                                           service_workers="block")
        self.kontexte.append(k)
        return k

    def authorize(self) -> str:
        """Gültiger Weg /authorize?... wie von claude.ai (nur Zeichen, die der Browser nicht umkodiert)."""
        _, challenge = pkce()
        return "/authorize?" + urlencode({
            "response_type": "code", "client_id": self.client_id, "redirect_uri": CLAUDE_RUECKSPRUNG,
            "code_challenge": challenge, "code_challenge_method": "S256", "state": "erfundener-zustand-4711",
            "resource": self.adresse + "/mcp"})

    async def oeffnen(self, kontext, rueckweg: str):
        seite = await kontext.new_page()
        await seite.goto(self.adresse + "/?rueckweg=" + quote(rueckweg, safe=""))
        return seite


@pytest.fixture
async def buehne(aiohttp_server, aiohttp_unused_port, browser, buha):
    port = aiohttp_unused_port()
    server = await aiohttp_server(dienst.app_bauen(buha.einstellungen(port), jetzt=buha.uhr), port=port)
    b = Buehne(browser, buha, server)
    yield b
    for k in b.kontexte:
        await k.close()


def knopf(seite, name):
    return seite.get_by_role("button", name=name, exact=True)


async def anmelden_ueber_die_ansicht(seite, buha):
    """Adresse eingeben, Code aus der Mail-Datei lesen, Code eingeben."""
    await expect(seite.locator("h1")).to_have_text("Anmelden")
    vorher = len(buha.mails_jetzt())
    await seite.get_by_label("E-Mail-Adresse", exact=True).fill(ADRESSE)
    await knopf(seite, "Code per Mail schicken").click()
    await expect(seite.get_by_label("Code aus der Mail", exact=True)).to_be_visible()
    mails = await buha.mails(vorher + 1)
    assert len(mails) == vorher + 1, "keine Mail mit Code"
    await seite.get_by_label("Code aus der Mail", exact=True).fill(code_aus(mails[-1]))
    await knopf(seite, "Anmelden").click()


async def zustimmungsseite(seite, ziel: str):
    await expect(seite).to_have_url(ziel)
    await expect(seite.get_by_text(WER, exact=True)).to_be_visible()
    await expect(knopf(seite, "Erlauben")).to_be_visible()
    await expect(knopf(seite, "Abbrechen")).to_be_visible()


# ---- AC-7: Rücksprung nach der Anmeldung ------------------------------------------------------------------------------

async def test_ac7_ruecksprung_nach_anmeldung(buehne):
    kontext = await buehne.kontext()
    weg = buehne.authorize()
    seite = await buehne.oeffnen(kontext, weg)
    await expect(seite.locator("h1")).to_have_text("Anmelden")
    assert "rueckweg" not in seite.url  # sofort aus der Adresse entfernt (history.replaceState)
    assert seite.url == buehne.adresse + "/"
    assert await seite.evaluate(GESPEICHERT) == weg
    await anmelden_ueber_die_ansicht(seite, buehne.buha)
    await zustimmungsseite(seite, buehne.adresse + weg)
    assert await seite.evaluate(GESPEICHERT) is None  # vor dem Weitergehen gelöscht


async def test_ac7_schon_angemeldet_geht_sofort_weiter(buehne):
    kontext = await buehne.kontext()
    await buehne.buha.anmelden_im_browser(kontext, buehne.adresse)
    weg = buehne.authorize()
    seite = await buehne.oeffnen(kontext, weg)
    await zustimmungsseite(seite, buehne.adresse + weg)
    assert await seite.evaluate(GESPEICHERT) is None
    assert len(buehne.buha.mails_jetzt()) == 1  # nur die Anmeldung vorab, keine zweite


# ---- AC-8: fremde und unsaubere Rückwege werden verworfen ---------------------------------------------------------------

UNSAUBER = {
    "fremde_adresse": "https://fremd.example/",
    "protokoll_relativ": "//fremd.example",
    "backslash": "/\\fremd",
    "backslash_spaeter": "/authorize?x=1\\y",
    "zeilenumbruch": "/authorize\n?client_id=erfunden",
    "steuerzeichen": "/authorize?\x01x=1",
    "anderer_pfad": "/api/belege",
    "authorize_ohne_fragezeichen": "/authorize",
    "zu_lang": "/authorize?x=" + "a" * 2040,  # 2052 Zeichen
}


@pytest.mark.parametrize("fall", list(UNSAUBER))
async def test_ac8_unsauberer_rueckweg_bleibt_auf_startseite(buehne, fall):
    kontext = await buehne.kontext()
    seite = await buehne.oeffnen(kontext, UNSAUBER[fall])
    await expect(seite.locator("h1")).to_have_text("Anmelden")
    assert "rueckweg" not in seite.url
    assert await seite.evaluate(GESPEICHERT) is None
    await anmelden_ueber_die_ansicht(seite, buehne.buha)
    await expect(seite.locator("h1")).to_have_text("Aufgaben")
    await seite.wait_for_timeout(500)  # ein falscher Sprung käme gleich nach der Anmeldung
    assert seite.url == buehne.adresse + "/"
    await expect(seite.locator("h1")).to_have_text("Aufgaben")
    assert await seite.evaluate(GESPEICHERT) is None


def test_ac8_laengengrenze_2048():
    assert len(UNSAUBER["zu_lang"]) > 2048
