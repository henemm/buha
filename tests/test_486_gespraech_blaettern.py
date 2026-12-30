"""#486: Eine laufende Frage an Claude gehört zu ihrem Beleg. Beim Weiterblättern steht „Claude antwortet …“ nur dort, und
Antwort, Buchung oder Fehler landen nur dort. Claude ist eine Attrappe, alle Namen und Beträge sind erfunden."""
from playwright.async_api import expect

from test_460_gespraech import _fragen, _haelt_an, _offen, kasten
from test_dienst import GEBUCHT_459, VORSCHLAG_459, buchungen_client, zahlungen_client  # noqa: F401
from test_oberflaeche import entscheidungen, pruef_seite, stimmt  # noqa: F401

FELD = "Frag nach Konto, Steuer oder Lieferant"


def verlauf(seite):
    return kasten(seite).locator(".hinweis-verlauf li")


async def _angehalten(pruef_seite, monkeypatch, **kw):
    seite = await _offen(pruef_seite, monkeypatch, VORSCHLAG_459, **kw)
    frei = await _haelt_an(seite)
    await _fragen(seite, "Ist das nicht Software?")
    await expect(kasten(seite).locator(".wartet")).to_be_visible()
    return seite, frei


async def _vor(seite):
    await seite.locator("#pruefNach").click()
    await expect(seite.locator("#pruefStand")).to_have_text("2 von 3")


async def _zurueck(seite):
    await seite.locator("#pruefVor").click()
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 3")


async def _angekommen(seite, frei):
    async with seite.expect_response(lambda a: a.request.method == "POST" and "/claude" in a.url) as antwort:
        frei.set()
    await (await antwort.value).finished()
    await seite.wait_for_timeout(200)


async def test_486_wartehinweis_steht_nur_am_gefragten_beleg(pruef_seite, monkeypatch):
    seite, frei = await _angehalten(pruef_seite, monkeypatch)
    await _vor(seite)
    await expect(verlauf(seite)).to_have_count(0)
    await expect(seite.locator("#steuerTeilenLink")).to_be_enabled()
    await expect(seite.locator("#pruefKasten > [inert]")).to_have_count(0)  # #485: nur der gefragte Beleg ist gesperrt
    await kasten(seite).get_by_placeholder(FELD).fill("Und das hier?")
    await expect(kasten(seite).locator("#gespraechFragen")).to_be_enabled()
    await _zurueck(seite)
    await expect(verlauf(seite)).to_have_text(["DuIst das nicht Software?", "Claude antwortet …"])
    await expect(seite.locator("#steuerTeilenLink")).to_be_disabled()
    await expect(seite.locator("#pruefKasten > [inert]").first).to_be_attached()
    await _angekommen(seite, frei)
    await expect(kasten(seite).locator("li.karte")).to_be_visible()
    await expect(kasten(seite).locator(".wartet")).to_have_count(0)
    await expect(seite.locator("#steuerTeilenLink")).to_be_enabled()


async def test_486_antwort_landet_nur_am_gefragten_beleg(pruef_seite, monkeypatch):
    seite, frei = await _angehalten(pruef_seite, monkeypatch)
    await _vor(seite)
    konto = await seite.locator("#wahlKonto").input_value()
    await _angekommen(seite, frei)
    await expect(verlauf(seite)).to_have_count(0)
    await expect(seite.locator("#wahlKonto")).to_have_value(konto)
    await _zurueck(seite)
    await expect(kasten(seite).locator("li.karte")).to_be_visible()
    await expect(seite.locator("#wahlKonto")).to_have_value("4964")


async def test_486_gebucht_waehrend_weitergeblaettert_nimmt_nur_diesen_beleg_weg(pruef_seite, monkeypatch):
    seite = await _offen(pruef_seite, monkeypatch, VORSCHLAG_459)
    await _fragen(seite, "Was ist das?")
    await expect(kasten(seite).locator("li.karte")).to_be_visible()
    frei = await _haelt_an(seite)
    await kasten(seite).get_by_role("button", name="So buchen").click()
    await _vor(seite)
    await kasten(seite).get_by_placeholder(FELD).fill("angefangen")
    andere = await seite.locator("#pruefSub").inner_text()
    await _angekommen(seite, frei)
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 2")
    await expect(seite.locator("#pruefSub")).to_have_text(andere)
    await expect(seite.locator("#pruefVor")).to_be_disabled()
    await expect(kasten(seite).get_by_placeholder(FELD)).to_have_value("angefangen")
    await expect(seite.locator("#leisteText")).to_have_text(GEBUCHT_459)
    await expect(stimmt(seite)).to_be_visible()
    assert [e[0] for e in entscheidungen(seite)] == [seite.sha["hosting-4471.pdf"]]


async def test_486_fehler_waehrend_weitergeblaettert_wartet_am_gefragten_beleg(pruef_seite, monkeypatch):
    seite = await _offen(pruef_seite, monkeypatch, claude=False)
    frei = await _haelt_an(seite)
    await _fragen(seite, "Was ist das?")
    await _vor(seite)
    await _angekommen(seite, frei)
    await expect(kasten(seite).get_by_role("alert")).to_be_hidden()
    await expect(kasten(seite).get_by_placeholder(FELD)).to_have_value("")
    await _zurueck(seite)
    await expect(kasten(seite).get_by_role("alert")).to_have_text("Claude ist hier ausgeschaltet.")
    await expect(kasten(seite).get_by_placeholder(FELD)).to_have_value("Was ist das?")
