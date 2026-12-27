"""PWA-26: Hauptansichten mit dem vollen axe-Regelsatz prüfen (hell und dunkel, schmal und breit).

Vorbild: unified-inbox-app:tests/test_oberflaeche_anmelden_code.py#axe_modul. Erfundene Daten aus den Fixtures von
test_oberflaeche.py; ein Verstoß (auch Kontrast) lässt den Test scheitern.
"""
import pytest
from playwright.async_api import expect

from test_oberflaeche import BREIT, HANDY, anhaenge_seite, belege_seite, buehne  # noqa: F401 – Fixtures

axe_modul = pytest.importorskip("axe_playwright_python.async_playwright")

ANSICHTEN = [("aufgaben", "/", "#anhangZeilen"), ("uebergabe", "/#uebergabe", "#uebergabe")]


async def verstoesse(seite):
    ergebnis = await axe_modul.Axe().run(seite)  # alle Regeln, keine Auswahl
    return [(v["id"], v["help"], [k["target"] for k in v["nodes"]]) for v in ergebnis.response["violations"]]


@pytest.mark.parametrize("schema", ["hell", "dunkel"])
@pytest.mark.parametrize("groesse", [HANDY, BREIT], ids=["handy", "breit"])
@pytest.mark.parametrize("name,pfad,anker", ANSICHTEN, ids=[a[0] for a in ANSICHTEN])
async def test_pwa26_hauptansicht_ohne_axe_verstoss(anhaenge_seite, name, pfad, anker, groesse, schema):
    seite = await anhaenge_seite(pfad=pfad, groesse=groesse, schema=schema)
    await expect(seite.locator(anker).first).to_be_visible()
    assert not (v := await verstoesse(seite)), (name, schema, groesse, v)


@pytest.mark.parametrize("schema", ["hell", "dunkel"])
async def test_pwa26_anmeldung_ohne_axe_verstoss(buehne, schema):
    seite = await buehne(HANDY, schema, anmelden=False)
    await expect(seite.locator("#anmeldung")).to_be_visible()
    assert not (v := await verstoesse(seite)), (schema, v)


@pytest.mark.parametrize("schema", ["hell", "dunkel"])
@pytest.mark.parametrize("groesse", [HANDY, BREIT], ids=["handy", "breit"])
async def test_pwa26_belege_ohne_axe_verstoss(belege_seite, groesse, schema):
    seite = await belege_seite(groesse=groesse)
    await seite.emulate_media(color_scheme="dark" if schema == "dunkel" else "light")
    await expect(seite.locator("#belegListe .zeile").first).to_be_visible()
    assert not (v := await verstoesse(seite)), ("belege", schema, groesse, v)
