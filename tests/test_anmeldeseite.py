"""#32: Anmeldeseite, Abmelden und gestaltete Code-Mail im echten Browser (Playwright, Chromium und WebKit).

Jeder Test beginnt ohne Sitzung in einem frischen Browser-Kontext und bedient die Ansicht wie der Nutzer (Feld füllen,
Knopf tippen, Meldung lesen); den Code liest er aus der Mail-Datei. Alle Adressen und Daten sind erfunden.
"""
import json
import re
import subprocess

import pytest

pytest.importorskip("playwright")
from playwright.async_api import expect  # noqa: E402

from belege import anmeldung, dienst, texte_de  # noqa: E402
from conftest import ADRESSE, code_aus  # noqa: E402

HANDY = (390, 844)
TASTATUR = (390, 500)  # iPhone mit offener Tastatur
SCHLUESSEL = "buha-anmeldung"
MERKER = "buha-notiz-gesehen"  # #238: gehört dem Gerät, darf nach der Anmeldung liegen bleiben
ZEHN_MINUTEN = 10 * 60_000
TAG = 86400
KEIN_NETZ = "Kein Netz. BuHa versucht es von selbst wieder."  # #281: Ladezeile ohne Antwort des Dienstes
GESTOERT = "BuHa ist gerade gestört, an deinem Netz liegt es nicht. BuHa versucht es von selbst wieder."

CODE_FEHLER = "Der Code stimmt nicht oder ist abgelaufen. Bitte einen neuen anfordern."
ZUVIELE = "Zu viele Codes in kurzer Zeit. Bitte in einer Viertelstunde noch einmal versuchen."
HINWEIS = "Gehört {adresse} zu BuHa, kommt gleich eine Mail mit einem sechsstelligen Code. Er gilt 10 Minuten."
NEUE_WORTLAUTE = {
    "anmeldung.adresse.titel": "Anmelden",
    "anmeldung.adresse.einleitung": "Mit deiner E-Mail-Adresse. Du bekommst einen Code per Mail, ein Passwort brauchst du nicht.",
    "anmeldung.adresse.label": "E-Mail-Adresse",
    "anmeldung.adresse.platzhalter": "name@beispiel.de",
    "anmeldung.adresse.knopf": "Code per Mail schicken",
    "anmeldung.code.titel": "Code eingeben",
    "anmeldung.code.hinweis": HINWEIS,
    "anmeldung.code.label": "Code aus der Mail",
    "anmeldung.code.knopf": "Anmelden",
    "anmeldung.code.spam": "Keine Mail da? Schau im Spam-Ordner nach.",
    "anmeldung.code.neu": "Neuen Code schicken",
    "anmeldung.code.andere": "Andere Adresse",
    "aufgaben.abmelden": "Abmelden",
}

STATUS_AUFGABEN = "fetch('/api/aufgaben', { cache: 'no-store' }).then(r => r.status)"
# #286: die Spur der App (Schlüssel buha.spur*) liegt daneben und zählt hier nicht mit.
SPEICHER = ("Object.fromEntries(Object.keys(localStorage).filter(k => !k.startsWith('buha.spur'))"
            ".map(k => [k, localStorage.getItem(k)]))")
EINTRAG = f"JSON.parse(localStorage.getItem('{SCHLUESSEL}'))"
JETZT = "Date.now()"


class Buehne:
    """Dienst mit eigenen Einstellungen und der Uhr aus buha.uhr; Seiten ohne vorherige Anmeldung."""

    def __init__(self, browser, buha, adresse):
        self.browser, self.buha, self.adresse = browser, buha, adresse
        self.kontexte = []

    async def kontext(self, groesse=HANDY, helfer=False):
        """Frischer Kontext ohne Sitzung; ohne `helfer` ist der Service Worker blockiert, damit `page.route` jeden
        Abruf der Seite sieht (Anfragen eines Service Workers fängt `page.route` nicht ab)."""
        k = await self.browser.new_context(viewport={"width": groesse[0], "height": groesse[1]}, locale="de-DE",
                                           service_workers="allow" if helfer else "block")
        self.kontexte.append(k)
        return k

    async def oeffnen(self, groesse=HANDY, kontext=None, helfer=False):
        kontext = kontext or await self.kontext(groesse, helfer)
        seite = await kontext.new_page()
        await seite.goto(self.adresse + "/")
        return seite

    async def anmelden_im_kontext(self, kontext):
        await self.buha.anmelden_im_browser(kontext, self.adresse)


@pytest.fixture
async def buehne(aiohttp_server, aiohttp_unused_port, browser, buha):
    port = aiohttp_unused_port()
    server = await aiohttp_server(dienst.app_bauen(buha.einstellungen(port), jetzt=buha.uhr), port=port)
    b = Buehne(browser, buha, f"http://{server.host}:{server.port}")
    yield b
    for k in b.kontexte:
        await k.close()


# ---- Locators: über Rolle, Beschriftung und Wortlaut, wie der Nutzer die Seite sieht ---------------------------------

def adressfeld(seite):
    return seite.get_by_label("E-Mail-Adresse", exact=True)


def codefeld(seite):
    return seite.get_by_label("Code aus der Mail", exact=True)


def knopf(seite, name):
    return seite.get_by_role("button", name=name, exact=True)


def konto(seite):
    """#266: Der Knopf „Konto“ steht, wo früher „Abmelden“ stand; „Abmelden“ ist ein Punkt in seinem Menü."""
    return knopf(seite, "Konto")


async def abmelden_waehlen(seite):
    if await konto(seite).get_attribute("aria-expanded") != "true":
        await konto(seite).click()
    await seite.get_by_role("menuitem", name="Abmelden", exact=True).click()


def verweis(seite, name):
    return seite.get_by_text(name, exact=True)


def sichtbar(seite, text):
    """Ein sichtbares Element mit genau diesem Text (die Fehlerzeile der Liste trägt denselben Wortlaut versteckt)."""
    return seite.get_by_text(text, exact=True).filter(visible=True)


async def schritt_1(seite):
    await expect(seite.locator("h1")).to_have_text("Anmelden")
    await expect(adressfeld(seite)).to_be_visible()
    await expect(knopf(seite, "Code per Mail schicken")).to_be_visible()


async def schritt_2(seite, adresse=ADRESSE):
    await expect(seite.locator("h1")).to_have_text("Code eingeben")
    await expect(sichtbar(seite, HINWEIS.format(adresse=adresse))).to_be_visible()
    await expect(codefeld(seite)).to_be_visible()
    await expect(knopf(seite, "Anmelden")).to_be_visible()


async def liste(seite):
    await expect(seite.locator("h1")).to_have_text("Aufgaben")
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await expect(konto(seite)).to_be_visible()


async def code_anfordern(seite, buha, adresse=ADRESSE):
    """Schritt 1 über die Ansicht; gibt den Code aus der neuen Mail zurück (bei fremder Adresse None)."""
    vorher = len(buha.mails_jetzt())
    await adressfeld(seite).fill(adresse)
    await knopf(seite, "Code per Mail schicken").click()
    await schritt_2(seite, adresse)
    if adresse != ADRESSE:
        return None
    mails = await buha.mails(vorher + 1)
    assert len(mails) == vorher + 1, "keine Mail mit Code"
    return code_aus(mails[-1])


async def code_eingeben(seite, code):
    await codefeld(seite).fill(code)
    await knopf(seite, "Anmelden").click()


def anderer(code):
    return f"{(int(code) + 1) % 1_000_000:06d}"


async def buha_cookies(seite):
    return [c for c in await seite.context.cookies() if c["name"] in ("buha", "__Host-buha")]


# ---- AC-1 -----------------------------------------------------------------------------------------------------------

async def test_ac1_ohne_sitzung_zeigt_anmeldeseite(buehne):
    seite = await buehne.oeffnen()
    await schritt_1(seite)
    await expect(sichtbar(seite, NEUE_WORTLAUTE["anmeldung.adresse.einleitung"])).to_be_visible()
    await expect(adressfeld(seite)).to_have_attribute("placeholder", "name@beispiel.de")
    await expect(seite.locator("#leer")).to_be_hidden()
    await expect(seite.get_by_text("Alles erledigt", exact=True)).to_be_hidden()
    await expect(konto(seite)).to_be_hidden()
    await expect(seite.locator("#fehler")).to_be_hidden()
    # Feld und Knopf stehen direkt unter der Kopfzeile, der Knopf unter dem Feld.
    kopf = await seite.locator("h1").bounding_box()
    feld = await adressfeld(seite).bounding_box()
    los = await knopf(seite, "Code per Mail schicken").bounding_box()
    assert kopf["y"] + kopf["height"] <= feld["y"] < los["y"]
    quellen = {n: (dienst.WEB / n).read_text(encoding="utf-8") for n in ("index.html", "app.js")}
    for name, quelle in quellen.items():
        for schluessel in ("anmeldung.adresse.titel", "anmeldung.adresse.einleitung", "anmeldung.adresse.label",
                           "anmeldung.adresse.platzhalter", "anmeldung.adresse.knopf"):
            assert NEUE_WORTLAUTE[schluessel] not in quelle, (schluessel, name)


# ---- AC-2 -----------------------------------------------------------------------------------------------------------

async def test_ac2_401_zeigt_anmeldung_netzfehler_zeigt_keine_verbindung(buehne):
    kontext = await buehne.kontext()
    seite = await kontext.new_page()
    # Netzfehler beim Abruf der Liste: Fehlerzeile, nicht die Anmeldeseite.
    await seite.route("**/api/aufgaben", lambda r: r.abort())
    await seite.goto(buehne.adresse + "/")
    await expect(seite.locator("#fehler span")).to_have_text(KEIN_NETZ)
    nochmal = knopf(seite, "Erneut versuchen")
    await expect(nochmal).to_be_visible()
    await expect(adressfeld(seite)).to_be_hidden()
    # Netz wieder da, keine Sitzung: Erneut versuchen führt zur Anmeldeseite (401).
    await seite.unroute("**/api/aufgaben")
    await nochmal.click()
    await schritt_1(seite)
    await expect(seite.locator("#fehler")).to_be_hidden()
    # #281: Status 5xx heißt gestört, nicht ohne Netz.
    await seite.route("**/api/aufgaben", lambda r: r.fulfill(status=503, content_type="application/json", body="{}"))
    await seite.reload()
    await expect(seite.locator("#fehler span")).to_have_text(GESTOERT)
    await expect(adressfeld(seite)).to_be_hidden()
    # Mit Sitzung führt Erneut versuchen zur Aufgabenliste.
    await buehne.anmelden_im_kontext(kontext)
    await seite.unroute("**/api/aufgaben")
    await knopf(seite, "Erneut versuchen").click()
    await liste(seite)
    await expect(seite.locator("#fehler")).to_be_hidden()


async def helfer_bereit(seite):
    """Der Service Worker hat die App bevorratet und betreut die Seite (wie in test_oberflaeche)."""
    await seite.evaluate("new Promise((fertig, fehler) => { const ende = Date.now() + 15000; const pruefen = () => "
                         "navigator.serviceWorker?.controller ? fertig() : Date.now() > ende ? fehler(new Error('kein Helfer')) "
                         ": setTimeout(pruefen, 50); pruefen(); })")


async def test_ac2_start_ohne_netz_zeigt_keine_verbindung(buehne):
    seite = await buehne.oeffnen(helfer=True)
    await schritt_1(seite)
    await helfer_bereit(seite)
    await seite.context.set_offline(True)
    await seite.reload()
    await expect(seite.locator("#fehler span")).to_have_text(KEIN_NETZ)
    nochmal = knopf(seite, "Erneut versuchen")
    await expect(nochmal).to_be_visible()
    await expect(adressfeld(seite)).to_be_hidden()
    await expect(seite.locator("h1")).not_to_have_text("Anmelden")
    await seite.context.set_offline(False)  # #240: das Netz ist zurück, die Anmeldung kommt ohne Tippen
    await schritt_1(seite)


# ---- AC-3 -----------------------------------------------------------------------------------------------------------

async def test_ac3_ganzer_weg_ueber_die_ansicht(buehne):
    seite = await buehne.oeffnen()
    await schritt_1(seite)
    code = await code_anfordern(seite, buehne.buha)
    await expect(codefeld(seite)).to_be_visible()
    await expect(sichtbar(seite, "Keine Mail da? Schau im Spam-Ordner nach.")).to_be_visible()
    await expect(verweis(seite, "Neuen Code schicken")).to_be_visible()
    await expect(verweis(seite, "Andere Adresse")).to_be_visible()
    await expect(konto(seite)).to_be_hidden()
    await code_eingeben(seite, code)
    await liste(seite)
    # „Konto“ (mit „Abmelden“ im Menü, #266) steht oben rechts in der Kopfzeile.
    abmelden = await konto(seite).bounding_box()
    kopf = await seite.locator("header").bounding_box()
    assert abmelden["x"] > HANDY[0] / 2
    assert kopf["y"] <= abmelden["y"] and abmelden["y"] + abmelden["height"] <= kopf["y"] + kopf["height"] + 1
    assert await seite.evaluate(STATUS_AUFGABEN) == 200
    assert len(await buha_cookies(seite)) == 1


async def test_ac3_adresse_im_hinweis_ist_text_kein_html(buehne):
    seite = await buehne.oeffnen()
    await schritt_1(seite)
    fremd = "<b>fett</b>@beispiel.example"
    await seite.evaluate("([s, a]) => localStorage.setItem(s, JSON.stringify({ adresse: a, bis: Date.now() + 5 * 60e3 }))",
                         [SCHLUESSEL, fremd])
    await seite.reload()
    await schritt_2(seite, fremd)
    # #13: die Seite hat eigene <b> (Kopf „Offene Anhänge“); gezählt wird nur ein eingeschleustes <b>fett</b>.
    assert await seite.evaluate("[...document.querySelectorAll('body b')].filter(b => b.textContent === 'fett').length") == 0
    assert fremd in await seite.locator("#hinweis").text_content()


async def test_ac3_adresse_mit_dollar_mustern_bleibt_unverfaelscht(buehne):
    seite = await buehne.oeffnen()
    await schritt_1(seite)
    for fremd in ("a$&b@x.de", "a$'b$`c$$d@x.de"):
        await seite.evaluate("([s, a]) => localStorage.setItem(s, JSON.stringify({ adresse: a, bis: Date.now() + 5 * 60e3 }))",
                             [SCHLUESSEL, fremd])
        await seite.reload()
        await schritt_2(seite, fremd)


async def test_ac4_unplausibler_eintrag_zeigt_schritt_1(buehne):
    seite = await buehne.oeffnen()
    await schritt_1(seite)
    for eintrag in ("{ adresse: '', bis: Date.now() + 60e3 }", "{ adresse: 'x@beispiel.example', bis: String(Date.now() + 60e3) }",
                    "{ adresse: 'x@beispiel.example', bis: Date.now() + 11 * 60e3 }"):
        await seite.evaluate(f"s => localStorage.setItem(s, JSON.stringify({eintrag}))", SCHLUESSEL)
        await seite.reload()
        await schritt_1(seite)
        assert await seite.evaluate(SPEICHER) == {}, eintrag


# ---- AC-4 -----------------------------------------------------------------------------------------------------------

async def test_ac4_schritt_2_uebersteht_neuladen(buehne):
    seite = await buehne.oeffnen()
    code = await code_anfordern(seite, buehne.buha)
    await seite.reload()
    await schritt_2(seite)
    # Wechsel in die Mail-App: iOS beendet die App im Hintergrund, sie startet neu im selben Gerät.
    kontext = seite.context
    await seite.close()
    seite = await buehne.oeffnen(kontext=kontext)
    await schritt_2(seite)
    await code_eingeben(seite, code)
    await liste(seite)


async def test_ac4_abgelaufen_oder_kaputt_zeigt_schritt_1(buehne):
    seite = await buehne.oeffnen()
    await code_anfordern(seite, buehne.buha)
    # Abgelaufen: bis liegt in der Vergangenheit.
    await seite.evaluate("s => { const e = JSON.parse(localStorage.getItem(s)); e.bis = Date.now() - 1000; "
                         "localStorage.setItem(s, JSON.stringify(e)); }", SCHLUESSEL)
    await seite.reload()
    await schritt_1(seite)
    assert await seite.evaluate(SPEICHER) == {}
    # Kein lesbares Objekt.
    for kaputt in ("{nicht lesbar", "null", "42"):
        await seite.evaluate("([s, w]) => localStorage.setItem(s, w)", [SCHLUESSEL, kaputt])
        await seite.reload()
        await schritt_1(seite)
        assert await seite.evaluate(SPEICHER) == {}, kaputt


async def test_ac4_im_speicher_nur_adresse_und_ablauf(buehne):
    seite = await buehne.oeffnen()
    await schritt_1(seite)
    assert await seite.evaluate(SPEICHER) == {}
    vorher = await seite.evaluate(JETZT)
    code = await code_anfordern(seite, buehne.buha)
    nachher = await seite.evaluate(JETZT)
    speicher = await seite.evaluate(SPEICHER)
    assert list(speicher) == [SCHLUESSEL]
    assert code not in speicher[SCHLUESSEL]
    eintrag = json.loads(speicher[SCHLUESSEL])
    assert set(eintrag) == {"adresse", "bis"}
    assert eintrag["adresse"] == ADRESSE
    assert vorher + ZEHN_MINUTEN - 1000 <= eintrag["bis"] <= nachher + ZEHN_MINUTEN + 1000
    # Auch nach einem falschen Code liegt nicht mehr darin.
    await code_eingeben(seite, anderer(code))
    await expect(sichtbar(seite, CODE_FEHLER)).to_be_visible()
    assert list(await seite.evaluate(SPEICHER)) == [SCHLUESSEL]
    assert set(await seite.evaluate(EINTRAG)) == {"adresse", "bis"}


async def test_ac4_eintrag_wird_bei_anmeldung_und_anderer_adresse_geloescht(buehne):
    seite = await buehne.oeffnen()
    await code_anfordern(seite, buehne.buha)
    await verweis(seite, "Andere Adresse").click()
    await schritt_1(seite)
    assert await seite.evaluate(SPEICHER) == {}
    code = await code_anfordern(seite, buehne.buha)
    await code_eingeben(seite, code)
    await liste(seite)
    assert set(await seite.evaluate(SPEICHER)) <= {MERKER}
    # Sitzung vorhanden, Eintrag noch da: die Liste zeigt sich, der Eintrag wird gelöscht.
    await seite.evaluate("s => localStorage.setItem(s, JSON.stringify({ adresse: 'x@beispiel.example', bis: Date.now() + 60e3 }))",
                         SCHLUESSEL)
    await seite.reload()
    await liste(seite)
    assert set(await seite.evaluate(SPEICHER)) <= {MERKER}
    # Abmelden: kein Eintrag.
    await abmelden_waehlen(seite)
    await schritt_1(seite)
    assert set(await seite.evaluate(SPEICHER)) <= {MERKER}


# ---- AC-5 -----------------------------------------------------------------------------------------------------------

async def test_ac5_neuer_code_ersetzt_den_alten(buehne):
    seite = await buehne.oeffnen()
    erster = await code_anfordern(seite, buehne.buha)
    await seite.evaluate("s => { const e = JSON.parse(localStorage.getItem(s)); e.bis = Date.now() + 60e3; "
                         "localStorage.setItem(s, JSON.stringify(e)); }", SCHLUESSEL)
    await codefeld(seite).fill("123")
    vorher = await seite.evaluate(JETZT)
    await verweis(seite, "Neuen Code schicken").click()
    mails = await buehne.buha.mails(2)
    assert len(mails) == 2, "keine zweite Mail"
    zweiter = code_aus(mails[-1])
    await schritt_2(seite)
    await expect(codefeld(seite)).to_have_value("")
    assert await seite.evaluate(EINTRAG + ".bis") >= vorher + ZEHN_MINUTEN - 1000  # der Ablauf beginnt neu
    if erster != zweiter:
        await code_eingeben(seite, erster)
        await expect(sichtbar(seite, CODE_FEHLER)).to_be_visible()
        await schritt_2(seite)
    await code_eingeben(seite, zweiter)
    await liste(seite)


async def test_ac5_andere_adresse_fuehrt_zu_schritt_1(buehne):
    seite = await buehne.oeffnen()
    await code_anfordern(seite, buehne.buha)
    await verweis(seite, "Andere Adresse").click()
    await schritt_1(seite)
    await expect(adressfeld(seite)).to_have_value("")
    await expect(codefeld(seite)).to_be_hidden()
    assert await seite.evaluate(SPEICHER) == {}


# ---- AC-6 -----------------------------------------------------------------------------------------------------------

async def test_ac6_falscher_code_zeigt_fehler(buehne):
    seite = await buehne.oeffnen()
    code = await code_anfordern(seite, buehne.buha)
    await code_eingeben(seite, anderer(code))
    meldung = sichtbar(seite, CODE_FEHLER)
    await expect(meldung).to_be_visible()
    await expect(codefeld(seite)).to_have_value("")
    await schritt_2(seite)
    assert await buha_cookies(seite) == []
    assert await seite.evaluate(STATUS_AUFGABEN) == 401
    await codefeld(seite).press_sequentially("1")
    await expect(seite.get_by_text(CODE_FEHLER, exact=True)).to_be_hidden()


# ---- AC-7 -----------------------------------------------------------------------------------------------------------

async def test_ac7_vierte_anforderung_zeigt_zu_viele_codes(buehne):
    buha = buehne.buha
    seite = await buehne.oeffnen()
    await code_anfordern(seite, buha)
    for anzahl in (2, 3):
        await verweis(seite, "Neuen Code schicken").click()
        assert len(await buha.mails(anzahl)) == anzahl
    await schritt_2(seite)
    bis = await seite.evaluate(EINTRAG + ".bis")
    # Vierte über „Neuen Code schicken“.
    await verweis(seite, "Neuen Code schicken").click()
    await expect(sichtbar(seite, ZUVIELE)).to_be_visible()
    await schritt_2(seite)
    assert await seite.evaluate(EINTRAG + ".bis") == bis  # nicht verlängert
    assert len(await buha.mails(4, sekunden=1.0)) == 3
    # Vierte über „Code per Mail schicken“.
    await verweis(seite, "Andere Adresse").click()
    await schritt_1(seite)
    await adressfeld(seite).fill(ADRESSE)
    await knopf(seite, "Code per Mail schicken").click()
    await expect(sichtbar(seite, ZUVIELE)).to_be_visible()
    await schritt_1(seite)
    assert await seite.evaluate(SPEICHER) == {}
    assert len(await buha.mails(4, sekunden=1.0)) == 3
    # 16 Minuten später geht es wieder.
    buha.uhr.vor(16 * 60)
    await knopf(seite, "Code per Mail schicken").click()
    await schritt_2(seite)
    assert len(await buha.mails(4)) == 4


# ---- AC-8 -----------------------------------------------------------------------------------------------------------

async def test_ac8_netz_weg_beim_anfordern(buehne):
    buha = buehne.buha
    seite = await buehne.oeffnen()
    await schritt_1(seite)
    await seite.route("**/api/anmeldung/code", lambda r: r.abort())
    await adressfeld(seite).fill(ADRESSE)
    los = knopf(seite, "Code per Mail schicken")
    await los.click()
    await expect(sichtbar(seite, "Keine Verbindung.")).to_be_visible()
    await schritt_1(seite)
    await expect(adressfeld(seite)).to_have_value(ADRESSE)
    await expect(los).to_be_enabled()
    assert await seite.evaluate(SPEICHER) == {}
    assert buha.mails_jetzt() == []
    await seite.unroute("**/api/anmeldung/code")
    await los.click()
    await schritt_2(seite)
    assert len(await buha.mails(1)) == 1
    # Auch „Neuen Code schicken“ ohne Netz: Meldung, Schritt 2 bleibt, nichts wird verlängert.
    bis = await seite.evaluate(EINTRAG + ".bis")
    await seite.route("**/api/anmeldung/code", lambda r: r.abort())
    await verweis(seite, "Neuen Code schicken").click()
    await expect(sichtbar(seite, "Keine Verbindung.")).to_be_visible()
    await schritt_2(seite)
    assert await seite.evaluate(EINTRAG + ".bis") == bis
    await seite.unroute("**/api/anmeldung/code")
    await verweis(seite, "Neuen Code schicken").click()
    assert len(await buha.mails(2)) == 2


async def test_ac8_netz_weg_beim_pruefen(buehne):
    seite = await buehne.oeffnen()
    code = await code_anfordern(seite, buehne.buha)
    await seite.route("**/api/anmeldung/pruefen", lambda r: r.abort())
    await code_eingeben(seite, code)
    await expect(sichtbar(seite, "Keine Verbindung.")).to_be_visible()
    await schritt_2(seite)
    await expect(codefeld(seite)).to_have_value(code)
    await expect(knopf(seite, "Anmelden")).to_be_enabled()
    assert list(await seite.evaluate(SPEICHER)) == [SCHLUESSEL]
    assert await buha_cookies(seite) == []
    await seite.unroute("**/api/anmeldung/pruefen")
    await knopf(seite, "Anmelden").click()
    await liste(seite)


# ---- AC-9 -----------------------------------------------------------------------------------------------------------

async def test_ac9_abmelden_zeigt_anmeldeseite(buehne):
    seite = await buehne.oeffnen()
    await code_eingeben(seite, await code_anfordern(seite, buehne.buha))
    await liste(seite)
    await abmelden_waehlen(seite)
    await schritt_1(seite)
    await expect(adressfeld(seite)).to_have_value("")
    await expect(seite.locator("#leer")).to_be_hidden()
    await expect(konto(seite)).to_be_hidden()
    assert await seite.evaluate(STATUS_AUFGABEN) == 401
    await seite.reload()
    await schritt_1(seite)
    await expect(konto(seite)).to_be_hidden()


async def test_ac9_nach_abmelden_ist_die_sitzung_beendet(buehne):
    seite = await buehne.oeffnen()
    await code_eingeben(seite, await code_anfordern(seite, buehne.buha))
    await liste(seite)
    alt = await buha_cookies(seite)
    assert len(alt) == 1
    zweites = await buehne.kontext()
    await buehne.anmelden_im_kontext(zweites)
    await abmelden_waehlen(seite)
    await schritt_1(seite)
    assert await buha_cookies(seite) == []
    # Mit dem alten Token: gesperrt.
    probe = await buehne.kontext()
    await probe.add_cookies(alt)
    assert (await probe.request.get(buehne.adresse + "/api/aufgaben")).status == 401
    # Das zweite Gerät bleibt angemeldet.
    assert (await zweites.request.get(buehne.adresse + "/api/aufgaben")).status == 200
    andere_seite = await buehne.oeffnen(kontext=zweites)
    await liste(andere_seite)


async def test_ac9_netz_weg_beim_abmelden_sitzung_bleibt(buehne):
    kontext = await buehne.kontext()
    await buehne.anmelden_im_kontext(kontext)
    seite = await buehne.oeffnen(kontext=kontext)
    await liste(seite)
    await seite.route("**/api/anmeldung/abmelden", lambda r: r.abort())
    async with seite.expect_event("requestfailed") as gescheitert:
        await abmelden_waehlen(seite)
    assert "/api/anmeldung/abmelden" in (await gescheitert.value).url
    await liste(seite)
    await expect(konto(seite)).to_be_enabled()
    if await konto(seite).get_attribute("aria-expanded") != "true":
        await konto(seite).click()
    await expect(seite.get_by_role("menuitem", name="Abmelden", exact=True)).to_be_enabled()
    assert await seite.evaluate(STATUS_AUFGABEN) == 200
    assert len(await buha_cookies(seite)) == 1
    await seite.unroute("**/api/anmeldung/abmelden")
    await abmelden_waehlen(seite)
    await schritt_1(seite)
    assert await seite.evaluate(STATUS_AUFGABEN) == 401


# ---- AC-10 ----------------------------------------------------------------------------------------------------------

async def test_ac10_beendete_sitzung_fuehrt_zur_anmeldeseite(buehne):
    buha = buehne.buha
    kontext = await buehne.kontext()
    await buehne.anmelden_im_kontext(kontext)
    seite = await buehne.oeffnen(kontext=kontext)
    await liste(seite)
    # Sitzung abgelaufen, die Liste zeigt gerade die Fehlerzeile: „Erneut versuchen“ führt zur Anmeldeseite.
    buha.uhr.vor(366 * TAG)
    await seite.route("**/api/aufgaben", lambda r: r.abort())
    await seite.reload()
    await expect(seite.locator("#fehler span")).to_have_text(KEIN_NETZ)
    await seite.unroute("**/api/aufgaben")
    await knopf(seite, "Erneut versuchen").click()
    await schritt_1(seite)
    await expect(seite.locator("#fehler")).to_be_hidden()
    # Neue Sitzung, die dann abläuft: Neuladen zeigt die Anmeldeseite.
    await buehne.anmelden_im_kontext(kontext)
    await seite.reload()
    await liste(seite)
    buha.uhr.vor(366 * TAG)
    await seite.reload()
    await schritt_1(seite)
    await expect(seite.locator("#fehler")).to_be_hidden()


# ---- AC-12: die gestaltete Mail im Browser --------------------------------------------------------------------------

MESSEN = """code => {
  const alle = [...document.body.querySelectorAll('*')];
  const el = alle.filter(e => e.textContent.trim() === code).pop();
  if (!el) return null;
  const s = getComputedStyle(el);
  let kasten = false;
  for (let e = el; e && e !== document.body; e = e.parentElement) {
    const k = getComputedStyle(e);
    if (k.backgroundColor !== 'rgba(0, 0, 0, 0)' && k.backgroundColor !== 'transparent' || parseFloat(k.borderTopWidth) > 0)
      kasten = true;
  }
  const r = el.getBoundingClientRect();
  return { groesse: parseFloat(s.fontSize), sperrung: parseFloat(s.letterSpacing) || 0, kasten,
           sichtbar: r.width > 0 && r.height > 0,
           ueberlauf: document.scrollingElement.scrollWidth > innerWidth };
}"""


async def test_ac12_gestaltete_mail_rendert_code_im_kasten(browser):
    code = "482915"
    kontext = await browser.new_context(viewport={"width": 360, "height": 800}, locale="de-DE")
    try:
        seite = await kontext.new_page()
        await seite.set_content(anmeldung.mail_html(code))
        for satz in ("Dein Anmeldecode für BuHa", "Gib ihn dort ein, wo du ihn angefordert hast. Er gilt 10 Minuten.",
                     "Nicht angefordert?",
                     "Dann kannst du diese Mail löschen. Ohne den Code geschieht nichts. Gib ihn an niemanden weiter."):
            await expect(seite.get_by_text(satz, exact=False).first).to_be_visible()
        assert "Dein Code:" not in await seite.inner_text("body")
        gemessen = await seite.evaluate(MESSEN, code)
        assert gemessen, "Code nicht als eigenes Element gefunden"
        assert gemessen["sichtbar"] and gemessen["kasten"], gemessen
        assert gemessen["groesse"] >= 28, gemessen
        assert gemessen["sperrung"] > 0, gemessen
        assert not gemessen["ueberlauf"], gemessen
        fett = await seite.evaluate("""() => { const e = [...document.body.querySelectorAll('*')]
          .filter(x => x.textContent.trim() === 'Nicht angefordert?').pop();
          return e ? Number(getComputedStyle(e).fontWeight) : 0; }""")
        assert fett >= 600
    finally:
        await kontext.close()


# ---- AC-13 ----------------------------------------------------------------------------------------------------------

def test_ac13_wortlaute_nur_im_katalog():
    for schluessel, wort in NEUE_WORTLAUTE.items():
        assert texte_de.TEXTE.get(schluessel) == wort, schluessel
    web, paket = dienst.WEB, dienst.WEB.parent
    quellen = {n: (web / n).read_text(encoding="utf-8") for n in ("index.html", "app.js", "app.css")}
    quellen.update({n: (paket / n).read_text(encoding="utf-8") for n in ("anmeldung.py", "dienst.py")})
    for schluessel, wort in NEUE_WORTLAUTE.items():
        teile = [t.strip() for t in wort.split("{adresse}") if t.strip()]
        for name, quelle in quellen.items():
            assert not [t for t in teile if t in quelle], (schluessel, name)


# ---- AC-14 ----------------------------------------------------------------------------------------------------------

async def _im_blick(seite, *elemente):
    assert await seite.evaluate("scrollY") == 0
    for el in elemente:
        kasten = await el.bounding_box()
        assert kasten and kasten["y"] >= 0 and kasten["y"] + kasten["height"] <= TASTATUR[1], kasten
        assert kasten["x"] >= 0 and kasten["x"] + kasten["width"] <= TASTATUR[0], kasten
    assert await seite.evaluate("document.scrollingElement.scrollWidth <= innerWidth")


async def test_ac14_feld_und_knopf_bleiben_sichtbar(buehne):
    seite = await buehne.oeffnen(TASTATUR)
    await schritt_1(seite)
    await _im_blick(seite, adressfeld(seite), knopf(seite, "Code per Mail schicken"))
    await code_anfordern(seite, buehne.buha)
    await _im_blick(seite, codefeld(seite), knopf(seite, "Anmelden"))


async def test_ac14_felder_fuer_vorschlag_des_iphone(buehne):
    seite = await buehne.oeffnen()
    await schritt_1(seite)
    feld = adressfeld(seite)
    await expect(feld).to_have_attribute("type", "email")
    await expect(feld).to_have_attribute("autocomplete", "email")
    await expect(feld).to_have_attribute("autocapitalize", "none")
    await code_anfordern(seite, buehne.buha)
    feld = codefeld(seite)
    await expect(feld).to_have_attribute("autocomplete", "one-time-code")
    await expect(feld).to_have_attribute("inputmode", "numeric")
    await expect(feld).to_have_attribute("maxlength", "12")


# ---- #238: Merker und „Aktualisiert“ erst nach der Anmeldung ---------------------------------------------------------

async def test_238_anmeldeseite_ohne_merker_erst_nach_anmeldung(buehne):
    """Spec #238, Klarstellung „Anmeldeseite“: Solange die Anmeldung zu sehen ist, kein Merker und keine Karte; erst die
    angemeldete App setzt den Merker eines neuen Geräts (eigene höchste Notiz), weiter ohne Karte."""
    hoechste = max(int(k.split(".")[1]) for k in texte_de.TEXTE if re.fullmatch(r"notiz\.\d+\.satz", k))
    seite = await buehne.oeffnen()
    await schritt_1(seite)
    await seite.wait_for_timeout(1500)  # Zeit für den Start der Notizen
    assert MERKER not in await seite.evaluate(SPEICHER)
    await expect(seite.locator("#neu")).to_be_hidden()
    code = await code_anfordern(seite, buehne.buha)
    assert MERKER not in await seite.evaluate(SPEICHER)
    await code_eingeben(seite, code)
    await liste(seite)
    for _ in range(50):
        if (await seite.evaluate(SPEICHER)).get(MERKER) == str(hoechste):
            break
        await seite.wait_for_timeout(100)
    assert (await seite.evaluate(SPEICHER)).get(MERKER) == str(hoechste)
    await expect(seite.locator("#neu")).to_be_hidden()
