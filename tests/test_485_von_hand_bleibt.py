"""#485: Was der Betreiber von Hand aufgeteilt oder geändert hat, verwirft weder „So buchen“ an der Claude-Karte noch ein
Ja; dann bucht nur „Stimmt so“. Der Dienst prüft dasselbe. Claude ist eine Attrappe, alle Namen und Beträge sind erfunden."""
import asyncio
import json

import pytest
from playwright.async_api import expect

from test_460_gespraech import EINZEL_TEILE_479, _fragen, _haelt_an, kasten
from test_483_aufteilung_nur_mit_teilen import SATZ_483, _gebuchte_teile, _teile
from test_dienst import (VORSCHLAG_459, _claude_206, _client_459, _entscheidungen, _gespraech_459,  # noqa: F401
                         buchungen_client, zahlungen_client)
from test_oberflaeche import baumarkt_119, entscheidungen, pruef_seite, pruefen_mit, stimmt, teil_satz, teil_tippen, teil_zeilen  # noqa: F401

SATZ_485 = "Deine Eingaben weichen vom Vorschlag ab. Du buchst sie mit „Stimmt so“."
ANSICHT = {"lieferant": 70102, "konto": 4964, "steuer": "402"}  # was „Stimmt so“ mit VORSCHLAG_459 in den Feldern schickt
TEILE = [{"schluessel": "402", "betrag": 10000, "steuer": 654}, {"schluessel": "", "betrag": 1900, "steuer": 0}]
ABSICHT = {"aktion": "buchen"}


async def _mit_vorschlag(pruef_seite, monkeypatch, *antworten):
    claude = _claude_206(monkeypatch, *antworten)
    seite = await pruefen_mit(pruef_seite, [baumarkt_119(stufe="unsicher")])
    seite.m.konfig.hinweis_claude = True
    seite.claude = claude
    await _fragen(seite, "Was ist das?")
    await expect(knopf(seite)).to_be_visible()
    return seite


def knopf(seite):
    return kasten(seite).get_by_role("button", name="So buchen")


async def _gesperrt(seite, satz=SATZ_485):
    await expect(kasten(seite).locator("li.karte").last).to_contain_text(satz)
    await expect(knopf(seite)).to_have_count(0)


async def _ja_bucht_nicht(seite, text="Ja", satz=SATZ_485):
    await _fragen(seite, text)
    await expect(kasten(seite).locator(".hinweis-verlauf li").last).to_have_text(satz)
    assert entscheidungen(seite) == []


async def _konten_von_hand(seite):
    await seite.locator("#kontenLink").click()
    zeilen = seite.locator("#kontoZeilen .konto-zeile")
    for i, (konto, betrag) in enumerate((("4930", "100,00"), ("4650", "19,00"))):
        await zeilen.nth(i).locator(".konto-wahl").select_option(konto)
        await zeilen.nth(i).locator(".konto-betrag").fill(betrag)
    return zeilen


async def _kontenteile(seite):
    return await seite.locator("#kontoZeilen .konto-zeile").evaluate_all(
        "l => l.map(z => [z.querySelector('.konto-wahl').value, z.querySelector('.konto-betrag').value])")


# ---- Befund 1: offene Konto-Aufteilung ----

async def test_485_offene_konto_aufteilung_bucht_nur_stimmt_so(pruef_seite, monkeypatch):
    seite = await _mit_vorschlag(pruef_seite, monkeypatch, VORSCHLAG_459)
    await _konten_von_hand(seite)
    await _gesperrt(seite)
    await _ja_bucht_nicht(seite)
    assert await _kontenteile(seite) == [["4930", "100,00"], ["4650", "19,00"]]
    await stimmt(seite).click()
    await expect(seite.get_by_text("Alle Buchungen geprüft.", exact=True)).to_be_visible()
    assert "4930" in _gebuchte_teile(seite)[0] and "4650" in _gebuchte_teile(seite)[0]


async def test_485_konto_aufteilung_aufgehoben_gibt_den_knopf_zurueck(pruef_seite, monkeypatch):
    seite = await _mit_vorschlag(pruef_seite, monkeypatch, VORSCHLAG_459)
    await seite.locator("#kontenLink").click()
    await _gesperrt(seite)
    await seite.locator("#kontenAufheben").click()
    await knopf(seite).click()
    await expect(seite.get_by_text("Alle Buchungen geprüft.", exact=True)).to_be_visible()
    assert len(entscheidungen(seite)) == 1


@pytest.mark.parametrize("antwort", [VORSCHLAG_459, EINZEL_TEILE_479], ids=["ein-satz", "teile"])
async def test_485_neue_antwort_laesst_die_konto_aufteilung_stehen(pruef_seite, monkeypatch, antwort):
    seite = await _mit_vorschlag(pruef_seite, monkeypatch, VORSCHLAG_459, antwort)
    await _konten_von_hand(seite)
    await seite.locator("#wahlLieferant").select_option("70104")
    await _fragen(seite, "Welches Konto passt?")
    await expect(kasten(seite).locator("li.karte")).to_have_count(2)
    assert await _kontenteile(seite) == [["4930", "100,00"], ["4650", "19,00"]]
    await expect(seite.locator("#wahlLieferant")).to_have_value("70104")
    await _gesperrt(seite)


# ---- Befund 2: Claudes Teile oder Felder danach von Hand geändert ----

@pytest.mark.parametrize("wie", ["betrag", "satz", "steuer", "weg"])
async def test_485_geaenderte_teile_bucht_nur_stimmt_so(pruef_seite, monkeypatch, wie):
    seite = await _mit_vorschlag(pruef_seite, monkeypatch, EINZEL_TEILE_479)
    await expect(teil_zeilen(seite)).to_have_count(2)
    if wie == "betrag":
        await teil_tippen(seite, 0, "betrag", "90,00")
        await teil_tippen(seite, 1, "betrag", "29,00")
    elif wie == "satz":
        await teil_satz(seite, 0, "19 %")
    elif wie == "steuer":
        await teil_tippen(seite, 0, "steuer", "6,50")
    else:
        await teil_zeilen(seite).nth(1).locator(".teil-weg").click()
    await _gesperrt(seite)
    vorher = await _teile(seite)
    await _ja_bucht_nicht(seite)
    assert await _teile(seite) == vorher
    if wie == "betrag":
        await stimmt(seite).click()
        await expect(seite.get_by_text("Alle Buchungen geprüft.", exact=True)).to_be_visible()
        assert _gebuchte_teile(seite) == ['[["402", 9000, 589], ["", 2900, 0]]']


async def test_485_zurueck_auf_claudes_werte_gibt_den_knopf_zurueck(pruef_seite, monkeypatch):
    seite = await _mit_vorschlag(pruef_seite, monkeypatch, EINZEL_TEILE_479)
    await teil_tippen(seite, 0, "betrag", "90,00")
    await _gesperrt(seite)
    await teil_tippen(seite, 0, "betrag", "100,00")
    await knopf(seite).click()
    await expect(seite.get_by_text("Alle Buchungen geprüft.", exact=True)).to_be_visible()
    assert _gebuchte_teile(seite) == ['[["402", 10000, 654], ["", 1900, 0]]']


@pytest.mark.parametrize("feld, wert", [("#wahlLieferant", "70104"), ("#wahlLieferant", "neu"), ("#wahlKonto", "4930"),
                                        ("#wahlSteuer", "k401"), ("#wahlSteuer", "")])
async def test_485_geaendertes_feld_bucht_nur_stimmt_so(pruef_seite, monkeypatch, feld, wert):
    seite = await _mit_vorschlag(pruef_seite, monkeypatch, VORSCHLAG_459)
    await seite.locator(feld).select_option(wert)
    await _gesperrt(seite)
    await _ja_bucht_nicht(seite)
    await expect(seite.locator(feld)).to_have_value(wert)


async def test_485_eingetippter_hinweis_geht_nicht_verloren(pruef_seite, monkeypatch):
    seite = await _mit_vorschlag(pruef_seite, monkeypatch, VORSCHLAG_459)
    await seite.locator("#hinweisText").fill("Unbekanntes Wort")
    await _gesperrt(seite)
    await seite.locator("#hinweisText").fill("")
    await expect(knopf(seite)).to_be_visible()


async def test_485_zustimmung_in_eigenen_worten_bucht_geaendertes_nicht(pruef_seite, monkeypatch):
    seite = await _mit_vorschlag(pruef_seite, monkeypatch, VORSCHLAG_459, ABSICHT)
    await seite.locator("#wahlKonto").select_option("4930")
    await _ja_bucht_nicht(seite, "Klingt gut, mach das so")
    await expect(seite.locator("#wahlKonto")).to_have_value("4930")


async def test_485_ein_satz_von_claude_hebt_geaenderte_teile_nicht_auf(pruef_seite, monkeypatch):
    seite = await _mit_vorschlag(pruef_seite, monkeypatch, EINZEL_TEILE_479, VORSCHLAG_459)
    await teil_tippen(seite, 0, "betrag", "90,00")
    await teil_tippen(seite, 1, "betrag", "29,00")
    await _fragen(seite, "Welches Konto passt?")
    await expect(kasten(seite).locator("li.karte")).to_have_count(2)
    assert [t[:2] for t in await _teile(seite)] == [["402", "90,00"], ["", "29,00"]]
    await _gesperrt(seite, SATZ_483)


async def test_485_waehrend_claude_antwortet_sind_die_felder_gesperrt(pruef_seite, monkeypatch):
    """Claude kann „buchen“ melden: Was inzwischen geändert würde, wüsste der Dienst nicht."""
    _claude_206(monkeypatch, VORSCHLAG_459)
    seite = await pruefen_mit(pruef_seite, [baumarkt_119(), baumarkt_119("zweiter.pdf", datum="2026-12-05", rechnungsnummer="B-120")])
    seite.m.konfig.hinweis_claude = True
    gesperrt = lambda: seite.locator("#wahlKonto").evaluate("e => !!e.closest('[inert]')")  # noqa: E731
    frei = await _haelt_an(seite)
    await _fragen(seite, "Was ist das?")
    await expect(kasten(seite).locator(".wartet")).to_be_visible()
    assert await gesperrt()
    await seite.locator("#pruefNach").click()  # ein anderer Beleg bleibt bedienbar
    await expect(seite.locator("#pruefStand")).to_have_text("2 von 2")
    assert not await gesperrt()
    await seite.locator("#pruefVor").click()
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 2")
    assert await gesperrt()
    frei.set()
    await expect(kasten(seite).locator(".wartet")).to_have_count(0)
    assert not await gesperrt()


async def test_485_seite_von_vorher_bucht_nicht(pruef_seite, monkeypatch):
    """Eine noch offene Seite von vor #485 schickt die Ansicht nicht mit (nachgestellt: sie fehlt unterwegs)."""
    seite = await _mit_vorschlag(pruef_seite, monkeypatch, VORSCHLAG_459)

    async def alt(route):
        if route.request.method != "POST":
            return await route.continue_()
        d = route.request.post_data_json
        d.pop("ansicht")
        await route.continue_(post_data=json.dumps(d))

    await seite.route("**/api/buchungen/*/claude*", alt)
    await knopf(seite).click()
    await expect(kasten(seite).locator(".hinweis-verlauf li").last).to_contain_text("Noch nicht gebucht: Diese Seite ist noch die alte Version.")
    assert entscheidungen(seite) == []


# ---- Gegenprüfung ----

ZWEI = [baumarkt_119(), baumarkt_119("zweiter.pdf", datum="2026-12-05", rechnungsnummer="B-120")]


@pytest.mark.parametrize("antwort", [VORSCHLAG_459, EINZEL_TEILE_479], ids=["ein-satz", "teile"])
async def test_485_spaeter_verlauf_ueberschreibt_eingaben_nicht(pruef_seite, monkeypatch, antwort):
    _claude_206(monkeypatch, antwort)
    seite = await pruefen_mit(pruef_seite, ZWEI)
    seite.m.konfig.hinweis_claude = True
    await _fragen(seite, "Was ist das?")
    await expect(knopf(seite)).to_be_visible()
    await seite.locator("#pruefNach").click()
    await expect(seite.locator("#pruefStand")).to_have_text("2 von 2")
    frei = asyncio.Event()

    async def halten(route):
        await frei.wait()
        await route.continue_()

    await seite.route("**/api/buchungen/*/claude*", halten)
    await seite.locator("#pruefVor").click()
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 2")
    await seite.locator("#wahlLieferant").select_option("70101")
    await seite.locator("#wahlKonto").select_option("4930")
    frei.set()
    await _gesperrt(seite)
    await expect(seite.locator("#wahlLieferant")).to_have_value("70101")
    await expect(seite.locator("#wahlKonto")).to_have_value("4930")


async def test_485_antwort_mit_teilen_laesst_den_eigenen_hinweis_stehen(pruef_seite, monkeypatch):
    seite = await _mit_vorschlag(pruef_seite, monkeypatch, VORSCHLAG_459, EINZEL_TEILE_479)
    await seite.locator("#hinweisText").fill("Unbekanntes Wort")
    await _fragen(seite, "Und mit zwei Sätzen?")
    await expect(kasten(seite).locator("li.karte")).to_have_count(2)
    await expect(seite.locator("#hinweisText")).to_have_value("Unbekanntes Wort")
    await _gesperrt(seite)


# ---- Dienst ----

async def _dienst(buchungen_client, monkeypatch, *antworten):
    c = await _client_459(buchungen_client, [baumarkt_119()])
    c.claude = _claude_206(monkeypatch, *antworten)
    sha = c.sha["baumarkt-119.pdf"]
    await _gespraech_459(c, sha, {"text": "Was ist das?"})
    return c, sha


ABWEICHEND = [
    (VORSCHLAG_459, {**ANSICHT, "konto": 4930}),
    (VORSCHLAG_459, {**ANSICHT, "steuer": None}),
    (VORSCHLAG_459, {**ANSICHT, "hinweis": "Büro"}),
    (VORSCHLAG_459, {**ANSICHT, "teile": [{"gegenkonto": 4930, "betrag": 10000}, {"gegenkonto": 4650, "betrag": 1900}]}),
    (VORSCHLAG_459, {"neuer_lieferant": "Muster GmbH", "konto": 4964, "steuer": "402"}),
    (VORSCHLAG_459, {}),
    (EINZEL_TEILE_479, {"teile": [{**TEILE[0], "betrag": 9000, "steuer": 589}, {**TEILE[1], "betrag": 2900}]}),
    (EINZEL_TEILE_479, {"teile": [{**TEILE[0], "steuer": 650}, TEILE[1]]}),
    (EINZEL_TEILE_479, {"teile": TEILE[:1]}),
    (EINZEL_TEILE_479, {"teile": [TEILE[0], TEILE[0]]}),
    (EINZEL_TEILE_479, {"teile": "x"}),
]


@pytest.mark.parametrize("antwort, ansicht", ABWEICHEND)
async def test_485_dienst_bucht_nichts_was_von_der_ansicht_abweicht(buchungen_client, monkeypatch, antwort, ansicht):
    v = antwort["vorschlag"]
    mehrere = "teile" in v
    if mehrere:
        ansicht = {"lieferant": v["lieferant"], "konto": v["konto"], "steuer": "mehrere", **ansicht}
    c, sha = await _dienst(buchungen_client, monkeypatch, antwort, ABSICHT)
    mit = {"aufteilung": mehrere, "ansicht": ansicht}
    r = await _gespraech_459(c, sha, {"buchen": True, **mit})
    assert r.status == 409 and await r.json() == {"fehler": "geaendert"}
    for text, aufrufe in (("ja", 1), ("Klingt gut, mach das so", 2)):
        d = await (await _gespraech_459(c, sha, {"text": text, **mit})).json()
        assert d["gebucht"] is False and (d["verlauf"][-1]["rolle"], d["verlauf"][-1]["text"]) == ("fehler", "geaendert")
        assert len(c.claude.eingaben) == aufrufe
    assert _entscheidungen(c) == []


async def test_485_dienst_reihenfolge_der_teile_ist_egal(buchungen_client, monkeypatch):
    c, sha = await _dienst(buchungen_client, monkeypatch, EINZEL_TEILE_479)
    v = EINZEL_TEILE_479["vorschlag"]
    d = await (await _gespraech_459(c, sha, {"buchen": True, "aufteilung": True, "ansicht": {
        "lieferant": v["lieferant"], "konto": v["konto"], "steuer": "mehrere", "teile": TEILE[::-1]}})).json()
    assert d["gebucht"] is True


@pytest.mark.parametrize("koerper", [{"buchen": True}, {"text": "ja"}, {"text": "Klingt gut, mach das so"}])
async def test_485_dienst_ohne_ansicht_bucht_nicht(buchungen_client, monkeypatch, koerper):
    c, sha = await _dienst(buchungen_client, monkeypatch, VORSCHLAG_459, ABSICHT)
    r = await c.post_an(f"/api/buchungen/{sha}/claude", json={"aufteilung": False, **koerper})
    d = await r.json()
    assert r.status == 200 and d["gebucht"] is False
    assert d["verlauf"][-1]["text"].startswith("Noch nicht gebucht: Diese Seite ist noch die alte Version.")
    assert _entscheidungen(c) == []


async def test_485_ansicht_nur_als_objekt(buchungen_client, monkeypatch):
    c, sha = await _dienst(buchungen_client, monkeypatch, VORSCHLAG_459)
    for wert in ([], "x", 1):
        assert (await _gespraech_459(c, sha, {"buchen": True, "ansicht": wert})).status == 400
    assert _entscheidungen(c) == []
