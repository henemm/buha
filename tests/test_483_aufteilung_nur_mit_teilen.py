"""#483: In der Steuer-Aufteilung bucht das Gespräch nie einen Vorschlag mit nur einem Steuersatz (Karte, getipptes Ja,
Dienst), und Blättern behält die Eingaben. Claude ist eine Attrappe, alle Namen und Beträge sind erfunden."""
import json
import sqlite3

import pytest
from playwright.async_api import expect

from test_460_gespraech import EINZEL_TEILE_479, _fragen, _haelt_an, kasten
from test_dienst import (VORSCHLAG_459, _claude_206, _client_459, _entscheidungen, _gespraech_459,  # noqa: F401
                         buchungen_client, zahlungen_client)
from test_oberflaeche import baumarkt_119, entscheidungen, pruef_seite, pruefen_mit, stimmt, teil_satz, teil_tippen, teil_zeilen  # noqa: F401

SATZ_483 = "Bei mehreren Steuersätzen buchst du mit „Stimmt so“."


async def _vorschlag_dann_aufteilung(pruef_seite, monkeypatch, *antworten):
    """Claude schlägt einen Satz vor, danach wechselt der Betreiber von Hand in die Steuer-Aufteilung."""
    claude = _claude_206(monkeypatch, *(antworten or (VORSCHLAG_459,)))
    seite = await pruefen_mit(pruef_seite, [baumarkt_119(stufe="unsicher")])
    seite.m.konfig.hinweis_claude = True
    seite.claude = claude
    await _fragen(seite, "Was ist das?")
    await expect(kasten(seite).get_by_role("button", name="So buchen")).to_be_visible()
    await seite.locator("#steuerTeilenLink").click()
    await expect(teil_zeilen(seite)).to_have_count(2)
    return seite


async def test_483_karte_bucht_in_der_aufteilung_keinen_einzelnen_satz(pruef_seite, monkeypatch):
    seite = await _vorschlag_dann_aufteilung(pruef_seite, monkeypatch)
    karte = kasten(seite).locator("li.karte")
    await expect(karte).to_contain_text(SATZ_483)
    await expect(karte.get_by_role("button")).to_have_count(0)
    assert entscheidungen(seite) == []


async def test_483_getipptes_ja_bucht_in_der_aufteilung_keinen_einzelnen_satz(pruef_seite, monkeypatch):
    seite = await _vorschlag_dann_aufteilung(pruef_seite, monkeypatch)
    await _fragen(seite, "Ja")
    await expect(kasten(seite).locator(".hinweis-verlauf li").last).to_have_text(SATZ_483)
    await expect(seite.locator("#aufteilen")).to_be_visible()
    assert entscheidungen(seite) == [] and len(seite.claude.eingaben) == 1


async def test_483_neue_antwort_mit_einem_satz_hebt_die_aufteilung_von_hand_nicht_auf(pruef_seite, monkeypatch):
    seite = await _vorschlag_dann_aufteilung(pruef_seite, monkeypatch, VORSCHLAG_459, VORSCHLAG_459)
    await teil_tippen(seite, 0, "betrag", "100,00")
    await teil_tippen(seite, 1, "betrag", "19,00")
    await _fragen(seite, "Welches Konto passt?")
    await expect(kasten(seite).locator("li.karte")).to_have_count(2)
    assert await _teile(seite) == [["402", "100,00", "6,54"], ["offen", "19,00", ""]]
    await expect(kasten(seite).get_by_role("button", name="So buchen")).to_have_count(0)
    await expect(kasten(seite).locator("li.karte").last).to_contain_text(SATZ_483)


async def test_483_vorschlag_mit_teilen_bucht_in_der_aufteilung_von_hand(pruef_seite, monkeypatch):
    seite = await _vorschlag_dann_aufteilung(pruef_seite, monkeypatch, VORSCHLAG_459, EINZEL_TEILE_479)
    await _fragen(seite, "Und mit zwei Sätzen?")
    await kasten(seite).get_by_role("button", name="So buchen").click()
    await expect(seite.get_by_text("Alle Buchungen geprüft.", exact=True)).to_be_visible()
    assert _gebuchte_teile(seite) == ['[["402", 10000, 654], ["", 1900, 0]]']


async def test_483_waehrend_claude_antwortet_oeffnet_sich_keine_aufteilung(pruef_seite, monkeypatch):
    """Claude kann „buchen“ melden: Eine inzwischen geöffnete Aufteilung wüsste der Dienst nicht."""
    _claude_206(monkeypatch, VORSCHLAG_459)
    seite = await pruefen_mit(pruef_seite, [baumarkt_119()])
    seite.m.konfig.hinweis_claude = True
    frei = await _haelt_an(seite)
    await _fragen(seite, "Was ist das?")
    await expect(seite.locator("#steuerTeilenLink")).to_be_disabled()
    frei.set()
    await expect(kasten(seite).locator("li.karte")).to_be_visible()
    await expect(seite.locator("#steuerTeilenLink")).to_be_enabled()


# ---- Blättern --------------------------------------------------------------------------------------------------------

def _gebuchte_teile(seite):
    db = sqlite3.connect(seite.m.buchungen_db)
    try:
        return [z[0] for z in db.execute("SELECT teile FROM entscheidung ORDER BY rowid")]
    finally:
        db.close()


def _teile(seite):
    return teil_zeilen(seite).evaluate_all(
        "l => l.map(z => [z.querySelector('.teil-satz').value, z.querySelector('.teil-betrag').value, z.querySelector('.teil-steuer').value])")


async def _weg_und_zurueck(seite):
    await seite.locator("#pruefNach").click()
    await expect(seite.locator("#pruefStand")).to_have_text("2 von 2")
    await expect(seite.locator("#aufteilen")).to_be_hidden()
    async with seite.expect_response(lambda a: "/claude" in a.url):
        await seite.locator("#pruefVor").click()
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 2")


ZWEI = [baumarkt_119(), baumarkt_119("zweiter.pdf", datum="2026-12-05", rechnungsnummer="B-120")]


@pytest.mark.parametrize("neu", [False, True], ids=["gewaehlt", "neu"])
async def test_483_blaettern_behaelt_lieferant_konto_und_teile(pruef_seite, neu):
    seite = await pruefen_mit(pruef_seite, ZWEI)
    await seite.locator("#steuerTeilenLink").click()
    if neu:
        await seite.locator("#wahlLieferant").select_option("neu")
        await seite.locator("#lieferantName").fill("Muster Gartenbau GmbH")
    else:
        await seite.locator("#wahlLieferant").select_option(label="Beispiel Feinkost GmbH")
    await seite.locator("#wahlKonto").select_option(label="Bewirtung")
    await teil_tippen(seite, 0, "betrag", "100,00")
    await teil_tippen(seite, 0, "steuer", "15,95")
    await teil_tippen(seite, 1, "betrag", "19,00")
    await teil_satz(seite, 1, "7 %")
    await _weg_und_zurueck(seite)
    await expect(seite.locator("#wahlLieferant")).to_have_value("neu" if neu else "70104")
    if neu:
        await expect(seite.locator("#lieferantName")).to_be_visible()
        await expect(seite.locator("#lieferantName")).to_have_value("Muster Gartenbau GmbH")
    await expect(seite.locator("#wahlKonto")).to_have_value("4650")
    assert await _teile(seite) == [["401", "100,00", "15,95"], ["402", "19,00", "1,24"]]
    await stimmt(seite).click()
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 1")
    assert _gebuchte_teile(seite) == ['[["401", 10000, 1595], ["402", 1900, 124]]']


async def test_483_blaettern_behaelt_die_eingaben_auch_bei_claudes_teilen(pruef_seite, monkeypatch):
    _claude_206(monkeypatch, EINZEL_TEILE_479)
    seite = await pruefen_mit(pruef_seite, ZWEI)
    seite.m.konfig.hinweis_claude = True
    await _fragen(seite, "Wie buche ich das?")
    await expect(teil_zeilen(seite)).to_have_count(2)
    await seite.locator("#wahlLieferant").select_option(label="Beispiel Mobilfunk AG")
    await teil_tippen(seite, 0, "betrag", "90,00")
    await _weg_und_zurueck(seite)
    await expect(kasten(seite).locator("li.karte")).to_have_count(1)
    await expect(seite.locator("#wahlLieferant")).to_have_value("70102")
    assert [t[:2] for t in await _teile(seite)] == [["402", "90,00"], ["", "19,00"]]


async def test_483_ohne_aufteilung_setzt_blaettern_wie_bisher_zurueck(pruef_seite):
    seite = await pruefen_mit(pruef_seite, ZWEI)
    await seite.locator("#wahlLieferant").select_option(label="Beispiel Feinkost GmbH")
    await _weg_und_zurueck(seite)
    await expect(seite.locator("#wahlLieferant")).to_have_value("70103")


# ---- Dienst ----------------------------------------------------------------------------------------------------------

EIN_TEIL = {"antwort": "Alles 7 %.", "vorschlag": {"lieferant": 70102, "konto": 4964, "teile": [{"schluessel": "402", "betrag": 11900}]}}


async def _dienst(buchungen_client, monkeypatch, *antworten):
    c = await _client_459(buchungen_client, [baumarkt_119()])
    c.claude = _claude_206(monkeypatch, *antworten)
    sha = c.sha["baumarkt-119.pdf"]
    await _gespraech_459(c, sha, {"text": "Was ist das?"})
    return c, sha


@pytest.mark.parametrize("vorschlag", [VORSCHLAG_459, EIN_TEIL], ids=["satz", "ein-teil"])
async def test_483_dienst_bucht_in_der_aufteilung_nichts_mit_einem_satz(buchungen_client, monkeypatch, vorschlag):
    c, sha = await _dienst(buchungen_client, monkeypatch, vorschlag, {"aktion": "buchen"})
    antwort = await _gespraech_459(c, sha, {"buchen": True, "aufteilung": True})
    assert antwort.status == 409 and await antwort.json() == {"fehler": "mehrere"}
    for text, aufrufe in (("ja", 1), ("Klingt gut, mach das so", 2)):  # Regel ohne Claude, dann Claudes Absicht „buchen“
        d = await (await _gespraech_459(c, sha, {"text": text, "aufteilung": True})).json()
        assert d["gebucht"] is False and (d["verlauf"][-1]["rolle"], d["verlauf"][-1]["text"]) == ("fehler", "mehrere")
        assert len(c.claude.eingaben) == aufrufe
    assert _entscheidungen(c) == []


@pytest.mark.parametrize("koerper", [{"buchen": True}, {"text": "ja"}, {"text": "Klingt gut, mach das so"}])
async def test_483_alte_seite_ohne_angabe_bucht_nicht_und_erfaehrt_warum(buchungen_client, monkeypatch, koerper):
    c, sha = await _dienst(buchungen_client, monkeypatch, VORSCHLAG_459, {"aktion": "buchen"})
    antwort = await c.post_an(f"/api/buchungen/{sha}/claude", json=koerper)
    d = await antwort.json()
    assert antwort.status == 200 and d["gebucht"] is False
    assert d["verlauf"][-1]["text"] == ("Noch nicht gebucht: Diese Seite ist noch die alte Version. Wähle oben rechts unter "
                                        "„Konto“ erst „Auf Neueres prüfen“ und dann „Aktualisieren“.")
    assert _entscheidungen(c) == []


async def test_483_angabe_nur_als_wahrheitswert(buchungen_client, monkeypatch):
    c, sha = await _dienst(buchungen_client, monkeypatch, VORSCHLAG_459)
    for wert in (0, 1, "false"):
        assert (await _gespraech_459(c, sha, {"buchen": True, "aufteilung": wert})).status == 400
    assert _entscheidungen(c) == []


async def test_483_alte_seite_zeigt_den_satz(pruef_seite, monkeypatch):
    """Eine Seite, die die Angabe nicht mitschickt (nachgestellt: die Angabe fehlt unterwegs), zeigt den Grund als Zeile."""
    _claude_206(monkeypatch, VORSCHLAG_459)
    seite = await pruefen_mit(pruef_seite, [baumarkt_119()])
    seite.m.konfig.hinweis_claude = True

    async def alt(route):
        if route.request.method != "POST":
            return await route.continue_()
        d = route.request.post_data_json
        d.pop("aufteilung")
        await route.continue_(post_data=json.dumps(d))

    await seite.route("**/api/buchungen/*/claude*", alt)
    await _fragen(seite, "Was ist das?")
    await kasten(seite).get_by_role("button", name="So buchen").click()
    await expect(kasten(seite).locator(".hinweis-verlauf li").last).to_contain_text("Noch nicht gebucht: Diese Seite ist noch die alte Version.")
    assert entscheidungen(seite) == []


# ---- Gegenprüfung ------------------------------------------------------------------------------------------------------

async def test_483_f1_wiederholter_vorschlag_nach_dem_blaettern_steht_wieder_in_den_feldern(pruef_seite, monkeypatch):
    _claude_206(monkeypatch, EINZEL_TEILE_479)  # antwortet jedes Mal gleich
    seite = await pruefen_mit(pruef_seite, ZWEI)
    seite.m.konfig.hinweis_claude = True
    await _fragen(seite, "Wie buche ich das?")
    await expect(teil_zeilen(seite)).to_have_count(2)
    await teil_tippen(seite, 0, "betrag", "90,00")
    await _weg_und_zurueck(seite)
    await _fragen(seite, "Nimm wieder deine Aufteilung")
    await expect(kasten(seite).locator("li.karte")).to_have_count(2)
    assert [t[:2] for t in await _teile(seite)] == [["402", "100,00"], ["", "19,00"]]


async def test_483_f2_aufteilung_von_hand_bleibt_auch_nach_claudes_teilen(pruef_seite, monkeypatch):
    seite = await _vorschlag_dann_aufteilung(pruef_seite, monkeypatch, VORSCHLAG_459, EINZEL_TEILE_479, VORSCHLAG_459)
    await _fragen(seite, "Und mit zwei Sätzen?")
    await expect(kasten(seite).locator("li.karte")).to_have_count(2)
    await teil_tippen(seite, 0, "betrag", "90,00")
    await _fragen(seite, "Welches Konto passt?")
    await expect(kasten(seite).locator("li.karte")).to_have_count(3)
    assert [t[:2] for t in await _teile(seite)] == [["402", "90,00"], ["", "19,00"]]
    await expect(kasten(seite).get_by_role("button", name="So buchen")).to_have_count(0)


async def test_483_f3_alte_seite_bekommt_keinen_vorschlag_mit_teilen(buchungen_client, monkeypatch):
    c = await _client_459(buchungen_client, [baumarkt_119()])
    _claude_206(monkeypatch, EINZEL_TEILE_479)
    sha = c.sha["baumarkt-119.pdf"]
    pfad = f"/api/buchungen/{sha}/claude"
    d = await (await c.post_an(pfad, json={"text": "Was ist das?"})).json()
    assert d["verlauf"][-1]["text"].startswith("Noch nicht gebucht: Diese Seite ist noch die alte Version.")
    assert [e["vorschlag"] for e in d["verlauf"]] == [None, None, None]
    alt = await (await c.get(pfad, headers=c.kopf)).json()
    neu = await (await c.get(pfad + "?teile=1", headers=c.kopf)).json()
    assert alt["verlauf"][1]["vorschlag"] is None and len(neu["verlauf"][1]["vorschlag"]["teile"]) == 2
