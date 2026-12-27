"""#284: Fenster „Claude“ in der Web-App (Variante A): Verbindungen sehen, trennen, Adresse kopieren.

Dienst mit fester Uhr, eine erfundene Verbindung legt der Test über die echten OAuth-Wege des Dienstes an. Bis der
Eintrag im Konto-Menü aus #266 im Hauptstand ist, öffnet jedes Element mit `data-oeffnet="claude"` das Fenster; der
Test fügt dafür einen Knopf in die Kopfzeile ein. Alle Daten sind erfunden.
"""
import re
from datetime import datetime, timezone

import pytest
from playwright.async_api import expect

from belege import dienst
from conftest import CLAUDE_RUECKSPRUNG, pkce
from test_oberflaeche import BREIT

TAG = 86400
# Kurz vor Mitternacht UTC: in Europe/Berlin (MEZ, +1) ist es schon der nächste Tag.
SEIT = datetime(2030, 3, 14, 23, 30, tzinfo=timezone.utc).timestamp()
ZULETZT = SEIT + 2 * TAG  # 16.03.2030 23:30 UTC
SEIT_TEXT, ZULETZT_TEXT = "Verbunden am 15.03.2030", "Zuletzt genutzt am 17.03.2030"
UNTER = "Claude kann über diese Verbindungen Belege lesen und offene Anhänge nach deinem Ja ablegen."
KEINE = "Noch keine Verbindung."
FRAGE = ("Verbindung vom 15.03.2030 trennen? Claude kann über sie danach nichts mehr in BuHa lesen oder ändern. "
         "Du kannst Claude später neu verbinden.")
FEHLER = "Das hat nicht geklappt. Bitte versuch es noch einmal."
SCHRITTE = ["In Claude: Einstellungen › Konnektoren › Eigenen Konnektor hinzufügen.", "Diese Adresse eintragen:",
            "„Verbinden“ wählen.", "BuHa öffnet sich: anmelden und „Erlauben“ wählen.",
            "Zurück in Claude: fertig. Die Verbindung steht dann hier."]
KOPIERT = "Kopiert."
KOPIEREN_FEHLER = "Kopieren ging nicht. Markiere die Adresse und kopiere sie selbst."

AUSLOESER = """() => {
    const b = document.createElement('button');
    b.type = 'button'; b.dataset.oeffnet = 'claude'; b.textContent = 'Claude';
    document.querySelector('header.top').append(b);
}"""
# WebKit von Playwright kennt keine Rechte für die Zwischenablage: writeText abfangen und den Wert merken.
ABLAGE_ABFANGEN = """Object.defineProperty(navigator, 'clipboard', {configurable: true, value: {
    writeText: t => { window.__kopiert = t; return Promise.resolve(); }, readText: () => Promise.resolve(window.__kopiert)}});"""
ABLAGE_KAPUTT = """Object.defineProperty(navigator, 'clipboard', {configurable: true, value: {
    writeText: () => Promise.reject(new DOMException('verweigert', 'NotAllowedError'))}});"""


async def verbindung_anlegen(app, uhr) -> dict:
    """Eine Verbindung wie von claude.ai: erste Ausstellung bei SEIT, Refresh-Rotation bei ZULETZT."""
    o = app[dienst.OAUTH]
    uhr.t = SEIT
    client_id = o.registrieren({"redirect_uris": [CLAUDE_RUECKSPRUNG]})["client_id"]
    verifier, challenge = pkce()
    code = await o.code_ausstellen(client_id, CLAUDE_RUECKSPRUNG, challenge)
    erstes = o.token({"grant_type": "authorization_code", "code": code, "code_verifier": verifier,
                      "client_id": client_id, "redirect_uri": CLAUDE_RUECKSPRUNG})
    uhr.t = ZULETZT
    neu = o.token({"grant_type": "refresh_token", "refresh_token": erstes["refresh_token"], "client_id": client_id})
    kennung = o.db.execute("SELECT DISTINCT familie FROM oauth_token").fetchone()[0]
    return {**neu, "client_id": client_id, "kennung": kennung}


@pytest.fixture
async def claude_seite(aiohttp_server, aiohttp_unused_port, browser, buha):
    """`oeffnen(schema, vorher)`: Dienst mit fester Uhr und einer Verbindung, angemeldeter Kontext in Ortszeit UTC (die
    App zeigt Europe/Berlin), Startseite geladen, Auslöser `data-oeffnet="claude"` in der Kopfzeile. `seite.anfragen`
    hält (Methode, Adresse) jeder Anfrage, `seite.verbindung` die erfundene Verbindung, `seite.oauth` den Speicher."""
    async def oeffnen(schema="hell", vorher=None):
        port = aiohttp_unused_port()
        server = await aiohttp_server(dienst.app_bauen(buha.einstellungen(port), jetzt=buha.uhr), port=port)
        adresse = f"http://{server.host}:{server.port}"
        verbindung = await verbindung_anlegen(server.app, buha.uhr)
        buha.uhr.vor(3600)
        kontext = await browser.new_context(viewport={"width": BREIT[0], "height": BREIT[1]}, locale="de-DE",
                                            timezone_id="UTC", color_scheme="dark" if schema == "dunkel" else "light",
                                            service_workers="block")  # sonst greift seite.route nicht
        await buha.anmelden_im_browser(kontext, adresse)
        seite = await kontext.new_page()
        seite.anfragen, seite.adresse = [], adresse
        seite.verbindung, seite.oauth = verbindung, server.app[dienst.OAUTH]
        seite.on("request", lambda a: seite.anfragen.append((a.method, a.url)))
        if vorher:
            await vorher(seite)
        await seite.goto(adresse + "/")
        await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
        await seite.evaluate(AUSLOESER)
        return seite

    return oeffnen


async def claude_oeffnen(seite):
    await seite.locator('[data-oeffnet="claude"]').click()
    dialog = seite.locator("dialog#claude")
    await expect(dialog).to_have_attribute("open", "")
    await expect(dialog.get_by_text(SEIT_TEXT)).to_be_visible()
    return dialog


def trennen_posts(seite) -> list[str]:
    return [u for m, u in seite.anfragen if m == "POST" and re.search(r"/api/claude/[0-9a-f]{32}/trennen$", u)]


# ---- AC-4 -----------------------------------------------------------------------------------------------------------

async def test_284_ac4_fenster_zeigt_verbindung_schritte_und_adresse(claude_seite):
    """GIVEN angemeldet mit einer erfundenen Verbindung WHEN der Auslöser „Claude“ gewählt wird THEN zeigt der Dialog
    Titel, Unterzeile, beide Daten (Europe/Berlin), „Trennen“, die fünf Schritte und die Adresse; Esc schließt ihn und
    der Fokus steht wieder auf dem Auslöser."""
    seite = await claude_seite()
    dialog = await claude_oeffnen(seite)
    await expect(seite.get_by_role("dialog", name="Claude", exact=True)).to_be_visible()
    await expect(dialog.get_by_role("heading", name="Claude", exact=True)).to_be_visible()
    await expect(dialog.get_by_text(UNTER, exact=True)).to_be_visible()
    await expect(dialog.get_by_text(ZULETZT_TEXT)).to_be_visible()
    await expect(dialog.get_by_role("button", name="Trennen", exact=True)).to_be_visible()
    for schritt in SCHRITTE:
        await expect(dialog.get_by_text(schritt)).to_be_visible()
    await expect(dialog.get_by_text(seite.adresse + "/mcp", exact=True)).to_be_visible()
    await expect(dialog.get_by_role("button", name="Kopieren", exact=True)).to_be_visible()
    assert any(m == "GET" and u.endswith("/api/claude") for m, u in seite.anfragen)  # frisch beim Öffnen
    await seite.keyboard.press("Escape")
    await expect(dialog).to_be_hidden()
    await expect(seite.locator('[data-oeffnet="claude"]')).to_be_focused()


# ---- AC-5 -----------------------------------------------------------------------------------------------------------

async def test_284_ac5_trennen_mit_rueckfrage_abbrechen_und_bestaetigen(claude_seite):
    """GIVEN das offene Fenster WHEN „Trennen“ THEN Rückfrage wörtlich mit Datum, Fokus auf „Abbrechen“; „Abbrechen“
    stellt die Karte ohne Anfrage wieder her; erneut „Trennen“ und bestätigen schickt den POST, lädt die Liste neu und
    zeigt „Noch keine Verbindung.“."""
    seite = await claude_seite()
    dialog = await claude_oeffnen(seite)
    trennen = dialog.get_by_role("button", name="Trennen", exact=True)
    abbrechen = dialog.get_by_role("button", name="Abbrechen", exact=True)
    await trennen.click()
    await expect(dialog.get_by_text(FRAGE)).to_be_visible()
    await expect(abbrechen).to_be_focused()
    await abbrechen.click()
    await expect(dialog.get_by_text(FRAGE)).to_be_hidden()
    await expect(dialog.get_by_text(SEIT_TEXT)).to_be_visible()
    await expect(trennen).to_have_count(1)
    assert trennen_posts(seite) == []
    assert [v["kennung"] for v in seite.oauth.verbindungen()] == [seite.verbindung["kennung"]]

    await trennen.click()
    await expect(abbrechen).to_be_focused()
    kennung = seite.verbindung["kennung"]
    async with seite.expect_response(lambda a: a.request.method == "POST"
                                     and a.url.endswith(f"/api/claude/{kennung}/trennen")) as post:
        await trennen.click()
    assert (await post.value).status == 200
    await expect(dialog.get_by_text(KEINE, exact=True)).to_be_visible()
    await expect(dialog.get_by_text(SEIT_TEXT)).to_have_count(0)
    nach_post = seite.anfragen[seite.anfragen.index(("POST", seite.adresse + f"/api/claude/{kennung}/trennen")):]
    assert ("GET", seite.adresse + "/api/claude") in nach_post  # Liste neu geladen
    assert seite.oauth.verbindungen() == []
    assert seite.oauth.access_gueltig(seite.verbindung["access_token"]) is False


async def test_284_ac5_trennen_scheitert_satz_in_der_karte(claude_seite):
    """GIVEN das offene Fenster und ein Dienst, der beim Trennen 500 liefert WHEN bestätigt wird THEN steht
    `claude.fehler` in der Karte, die Verbindung bleibt."""
    seite = await claude_seite()

    async def kaputt(route):
        await route.fulfill(status=500, content_type="application/json", body='{"fehler": "intern"}')

    await seite.route(re.compile(r".*/api/claude/[0-9a-f]{32}/trennen$"), kaputt)
    dialog = await claude_oeffnen(seite)
    trennen = dialog.get_by_role("button", name="Trennen", exact=True)
    await trennen.click()
    await expect(dialog.get_by_role("button", name="Abbrechen", exact=True)).to_be_focused()
    await trennen.click()
    await expect(dialog.get_by_text(FEHLER, exact=True)).to_be_visible()
    await expect(dialog.get_by_text(SEIT_TEXT)).to_be_visible()
    assert len(trennen_posts(seite)) == 1
    assert [v["kennung"] for v in seite.oauth.verbindungen()] == [seite.verbindung["kennung"]]


# ---- AC-6 -----------------------------------------------------------------------------------------------------------

async def test_284_ac6_kopieren_legt_adresse_in_die_zwischenablage(claude_seite, browser):
    """GIVEN das offene Fenster WHEN „Kopieren“ THEN steht die Adresse in der Zwischenablage und „Kopiert.“ wird über
    aria-live="polite" angesagt."""
    chromium = browser.browser_type.name == "chromium"

    async def vorher(seite):
        if chromium:
            await seite.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=seite.adresse)
        else:
            await seite.add_init_script(ABLAGE_ABFANGEN)

    seite = await claude_seite(vorher=vorher)
    dialog = await claude_oeffnen(seite)
    await dialog.get_by_role("button", name="Kopieren", exact=True).click()
    await expect(dialog.locator('[aria-live="polite"]').filter(has_text=KOPIERT)).to_have_count(1)
    assert await seite.evaluate("navigator.clipboard.readText()") == seite.adresse + "/mcp"


async def test_284_ac6_kopieren_scheitert_mit_hinweis(claude_seite):
    """GIVEN eine Zwischenablage, die verweigert WHEN „Kopieren“ THEN steht `claude.kopieren.fehler` da, nicht „Kopiert.“."""
    async def vorher(seite):
        await seite.add_init_script(ABLAGE_KAPUTT)

    seite = await claude_seite(vorher=vorher)
    dialog = await claude_oeffnen(seite)
    await dialog.get_by_role("button", name="Kopieren", exact=True).click()
    await expect(dialog.get_by_text(KOPIEREN_FEHLER, exact=True)).to_be_visible()
    await expect(dialog.get_by_text(KOPIERT, exact=True)).to_have_count(0)


# ---- AC-8 -----------------------------------------------------------------------------------------------------------

async def mit_rueckfrage(claude_seite, schema):
    seite = await claude_seite(schema=schema)
    dialog = await claude_oeffnen(seite)
    await dialog.get_by_role("button", name="Trennen", exact=True).click()
    await expect(dialog.get_by_text(FRAGE)).to_be_visible()
    return seite, dialog


@pytest.mark.parametrize("schema", ["hell", "dunkel"])
async def test_284_ac8_knoepfe_44px_und_mit_namen(claude_seite, schema):
    """GIVEN das offene Fenster mit Rückfrage, hell und dunkel THEN ist jeder sichtbare Knopf im Dialog mindestens
    44 px hoch und hat einen zugänglichen Namen."""
    seite, dialog = await mit_rueckfrage(claude_seite, schema)
    knoepfe = dialog.get_by_role("button")
    anzahl = await knoepfe.count()
    assert anzahl >= 4, anzahl  # Schließen, Trennen, Abbrechen, Kopieren
    for i in range(anzahl):
        knopf = knoepfe.nth(i)
        box = await knopf.bounding_box()
        rolle = (await knopf.aria_snapshot()).splitlines()[0]
        assert re.match(r'- button "[^"]*\S[^"]*"', rolle), rolle
        assert box and box["height"] >= 44, (rolle, box)


@pytest.mark.parametrize("schema", ["hell", "dunkel"])
async def test_284_ac8_ohne_axe_verstoss(claude_seite, schema):
    """GIVEN das offene Fenster mit Rückfrage, hell und dunkel THEN meldet axe (voller Regelsatz wie PWA-26) nichts."""
    axe_modul = pytest.importorskip("axe_playwright_python.async_playwright")
    seite, _ = await mit_rueckfrage(claude_seite, schema)
    ergebnis = await axe_modul.Axe().run(seite)
    verstoesse = [(v["id"], v["help"], [k["target"] for k in v["nodes"]]) for v in ergebnis.response["violations"]]
    assert not verstoesse, (schema, verstoesse)
