"""#492: Eine Zahlung mit einem Beleg, den kein Lauf bucht, steht in den Aufgaben und lässt sich richtigstellen.
Alle Namen, Tage und Beträge sind erfunden."""
from datetime import date
from decimal import Decimal

import pytest
from playwright.async_api import expect

from belege import dienst, uebergaben, zuordnung
from belege.auslesen import Angaben
from conftest import buchungsdaten, zahlung
from test_dienst import (_a167, _angaben_167, _aufgaben_171, _beleg_167, _zuordnen, buchungen_client,  # noqa: F401
                         zahlungen_client)
from test_oberflaeche import KEIN_SEITLICHES_ROLLEN, anhaenge_seite  # noqa: F401

NAME = "Beispiel Software GmbH"
ZEIT = "2026-12-04T05:17:00+00:00"


def _alt_und_neu(c, sammel=False):
    """Z1 (10.12.2026, 119,00 €) trägt die Verlängerung vom Vorjahr; sie hat die richtige Rechnung ersetzt."""
    buchungsdaten(c.m.buchungen_db, [])
    richtig = _beleg_167(c, "Verlängerung 2026", "verlaengerung-2026.pdf", 11900, "2026-12-09", NAME, zugeordnet_an="Z1")
    vorjahr = _beleg_167(c, "Verlängerung 2025", "verlaengerung-2025.pdf", 9900, "2025-12-09", NAME)
    s = zuordnung.Speicher(c.m.bewegungen)
    assert s.nachreichen("Z1", vorjahr, 11900, ZEIT, regel="manuell", ersetzt=richtig)
    return richtig, vorjahr


async def _client(zahlungen_client, **kw):
    return await zahlungen_client([zahlung("Z1", "2026-12-10", -11900, NAME, "Verlängerung")], **kw)


def _zurueck(c, sha, **mehr):
    return c.post_an(f"/api/buchungen/{sha}/ersetzen-zurueck", json={"zahlung": "Z1", **mehr})


async def test_zahlung_mit_ungebuchtem_beleg_steht_in_den_aufgaben(zahlungen_client):
    c = await _client(zahlungen_client, anhaenge=[_a167("offen.pdf")])
    _, vorjahr = _alt_und_neu(c)
    _angaben_167(c, "offen.pdf", 11900, "2026-12-09", NAME)
    daten = await _aufgaben_171(c)
    [z] = daten["zahlungen"]
    assert (z["finom_id"], z["datum"], z["betrag"]) == ("Z1", "2026-12-10", -11900)
    assert z["beleg"] == {"sha256": vorjahr, "dateiname": "verlaengerung-2025.pdf", "datum": "2025-12-09", "betrag": 9900,
                          "waehrung": "EUR", "grund": "start", "ab": "2026-01-01", "sammel": False, "ersetzt": "verlaengerung-2026.pdf"}
    assert [v["sha256"] for v in z["vorschlaege"]] == [c.m.sha("offen.pdf")]
    assert daten["stapel"][0]["zahlungen"] == []  # die Zahlung hat einen Beleg, der Anhang schlägt sie nicht vor


async def test_ersetzen_zurueck_bringt_die_rechnung_wieder_ins_paket_und_rueckgaengig_geht(zahlungen_client):
    c = await _client(zahlungen_client)
    richtig, vorjahr = _alt_und_neu(c)
    buchungsdaten(c.m.buchungen_db, [dict(sha256=richtig, konto=70001, gegenkonto=6805, betrag=11900, datum="2026-12-09")])
    k, jahr = c.app[dienst.KONFIG], (date(2026, 1, 1), date(2026, 12, 31))
    gebucht, offen, _ = uebergaben.bestand(k, *jahr)
    assert gebucht == [] and [(o["sha256"], o["grund"]) for o in offen] == [(vorjahr, "Beleg vor dem Startdatum")]
    antwort = await _zurueck(c, vorjahr)
    assert (antwort.status, await antwort.json()) == (200, {"zahlungen": [richtig]})
    assert (await _aufgaben_171(c))["zahlungen"] == []
    assert zuordnung.Speicher(c.m.bewegungen).lese()[1] == [("Z1", richtig)]
    gebucht, offen, _ = uebergaben.bestand(k, *jahr)
    assert vorjahr not in {b["sha256"] for b in gebucht + offen} and richtig in {b["sha256"] for b in gebucht + offen}
    assert (await _zurueck(c, richtig)).status == 409  # davor war nichts
    assert (await _zurueck(c, richtig, wieder=True)).status == 200
    assert (await _aufgaben_171(c))["zahlungen"][0]["beleg"]["sha256"] == vorjahr
    assert (await _zurueck(c, vorjahr)).status == 200  # und noch einmal


async def test_ersetzen_zurueck_prueft_die_anfrage(zahlungen_client):
    c = await _client(zahlungen_client)
    _, vorjahr = _alt_und_neu(c)
    pfad = f"/api/buchungen/{vorjahr}/ersetzen-zurueck"
    assert [(await c.post_an(pfad, json=j)).status for j in ({}, [], {"zahlung": 1}, {"zahlung": "Z1", "wieder": "ja"})] == [400] * 4
    assert (await c.post_an(pfad, json={"zahlung": "Z9"})).status == 409
    assert (await c.post_an(f"/api/buchungen/{'0' * 64}/ersetzen-zurueck", json={"zahlung": "Z1"})).status == 404


async def test_altes_ersetzen_laesst_sich_nach_dem_nachtrag_zuruecknehmen(zahlungen_client):
    # GIVEN ein Ersetzen von vor #492: „falsche Zahlung“ und Zuordnung im selben Augenblick
    c = await _client(zahlungen_client)
    buchungsdaten(c.m.buchungen_db, [])
    richtig = _beleg_167(c, "Verlängerung 2026", "verlaengerung-2026.pdf", 11900, "2026-12-09", NAME, zugeordnet_an="Z1")
    vorjahr = _beleg_167(c, "Verlängerung 2025", "verlaengerung-2025.pdf", 9900, "2025-12-09", NAME)
    s = zuordnung.Speicher(c.m.bewegungen)
    assert s.stimmt_nicht(richtig, "falsche_zahlung", ZEIT) == ["Z1"] and s.nachreichen("Z1", vorjahr, 11900, ZEIT, regel="manuell")
    assert (await _aufgaben_171(c))["zahlungen"][0]["beleg"]["ersetzt"] is None
    assert s.ersetzungen_nachtragen(ZEIT) == 1
    assert (await _aufgaben_171(c))["zahlungen"][0]["beleg"]["ersetzt"] == "verlaengerung-2026.pdf"
    assert (await _zurueck(c, vorjahr)).status == 200 and s.lese()[1] == [("Z1", richtig)]


async def test_anderer_beleg_ersetzt_den_ungebuchten(zahlungen_client):
    c = await _client(zahlungen_client, anhaenge=[_a167("offen.pdf")])
    _, vorjahr = _alt_und_neu(c)
    suche = await c.get("/api/zahlungen/Z1/suche?q=offen", headers=c.kopf)
    assert suche.status == 200
    antwort = await _zuordnen(c, "Z1", c.m.sha("offen.pdf"), koerper={"sha256": c.m.sha("offen.pdf"), "ersetzt": vorjahr})
    assert antwort.status == 200, await antwort.text()
    assert zuordnung.Speicher(c.m.bewegungen).lese()[1] == [("Z1", c.m.sha("offen.pdf"))]
    assert zuordnung.lies_ersetzt(c.m.bewegungen)[vorjahr]["durch"] == c.m.sha("offen.pdf")


async def test_veralteter_stand_ersetzt_keinen_beleg_den_er_nicht_kennt(zahlungen_client):
    # GIVEN eine Seite, die von dem Beleg an der Zahlung nichts weiß oder noch einen anderen zeigt
    c = await _client(zahlungen_client, anhaenge=[_a167("offen.pdf")])
    richtig, vorjahr = _alt_und_neu(c)
    offen = c.m.sha("offen.pdf")
    for mehr in ({}, {"ersetzt": richtig}, {"ersetzt": None}, {"ersetzt": 1}):
        assert (await _zuordnen(c, "Z1", offen, koerper={"sha256": offen, **mehr})).status == 404
    assert zuordnung.Speicher(c.m.bewegungen).lese()[1] == [("Z1", vorjahr)]


async def test_wieder_geht_nur_nach_einem_zuruecknehmen(zahlungen_client):
    c = await _client(zahlungen_client)
    richtig, vorjahr = _alt_und_neu(c)
    s = zuordnung.Speicher(c.m.bewegungen)
    assert (await _zurueck(c, vorjahr, wieder=True)).status == 409  # noch nichts zurückgenommen
    assert s.lese()[1] == [("Z1", vorjahr)]
    assert (await _zurueck(c, vorjahr)).status == 200 and (await _zurueck(c, richtig, wieder=True)).status == 200
    assert (await _zurueck(c, vorjahr, wieder=True)).status == 409  # das letzte war schon das Wiederherstellen
    assert s.lese()[1] == [("Z1", vorjahr)]
    assert (await _zurueck(c, vorjahr)).status == 200 and (await _zurueck(c, richtig, wieder=True)).status == 200


async def test_buchung_folgt_und_sammelzahlung(zahlungen_client):
    c = await zahlungen_client([zahlung("Z1", "2026-12-10", -11900, NAME), zahlung("Z2", "2026-12-11", -20000, NAME)])
    buchungsdaten(c.m.buchungen_db, [])
    _beleg_167(c, "neu", "neu.pdf", 11900, "2026-12-09", NAME, zugeordnet_an="Z1")  # bucht der nächste Lauf
    teile = [_beleg_167(c, f"alt {i}", f"alt-{i}.pdf", 10000, "2025-12-09", NAME) for i in (1, 2)]
    zuordnung.Speicher(c.m.bewegungen).speichere({}, [("Z2", s, 10000, "sammel") for s in teile], ZEIT)
    [z] = (await _aufgaben_171(c))["zahlungen"]
    assert z["finom_id"] == "Z2" and z["beleg"]["sammel"] and z["vorschlaege"] == [] and z["beleg"]["ersetzt"] is None


async def test_eigenbeleg_kommt_nicht_als_ruecknahme(zahlungen_client):
    c = await _client(zahlungen_client)
    buchungsdaten(c.m.buchungen_db, [])
    eigen = _beleg_167(c, "Eigenbeleg", "Eigenbeleg.pdf", 11900, "2026-12-10")
    s = zuordnung.Speicher(c.m.bewegungen)
    s.speichere({eigen: Angaben(art="rechnung", brutto=Decimal(119), datum="2026-12-10", hinweis="eigenbeleg")}, [], ZEIT)
    assert s.nachreichen("Z1", eigen, 11900, ZEIT, regel="eigenbeleg")
    alt = _beleg_167(c, "alt", "alt.pdf", 11900, "2025-12-09", NAME)
    assert s.nachreichen("Z1", alt, 11900, ZEIT, regel="manuell")
    assert (await _aufgaben_171(c))["zahlungen"][0]["beleg"]["ersetzt"] is None


# ---- Im Browser ----

def _vorher(ersetzt=True):
    async def vorher(seite):
        class C:
            m = seite.m
        if ersetzt:
            seite.shas = _alt_und_neu(C)
        else:
            buchungsdaten(seite.m.buchungen_db, [])
            seite.shas = _beleg_167(C, "alt", "rechnung-alt.pdf", 11900, "2025-12-30", NAME, zugeordnet_an="Z1")
    return vorher


async def _seite(anhaenge_seite, ersetzt=True, **kw):
    return await anhaenge_seite([], zahlungen=[zahlung("Z1", "2026-12-10", -11900, NAME, "Verlängerung")], vorher=_vorher(ersetzt), **kw)


@pytest.mark.parametrize("groesse", [(1440, 900), (390, 844)])
async def test_ansicht_zeigt_beide_werte_und_nimmt_das_ersetzen_zurueck(anhaenge_seite, tmp_path, groesse):
    seite = await _seite(anhaenge_seite, groesse=groesse)
    zeile = seite.locator("#zahlungZeilen .zeile")
    await expect(zeile.locator(".marke")).to_have_text("Nicht gebucht")
    await zeile.click()
    kasten = seite.locator("#zahlung .ohne-buchung")
    await expect(seite.locator("#zahlung .dkopf")).to_have_text("Zahlung mit Beleg, nicht gebucht")
    await expect(kasten).to_contain_text("Er ist älter als der 01.01.2026. Erst ab diesem Tag bucht BuHa.")
    await expect(kasten.locator(".vergleich div").nth(0).locator("dt, dd")).to_have_text(["Beleg", "99,00 €", "09.12.2025"])
    await expect(kasten.locator(".vergleich div").nth(1).locator("dt, dd")).to_have_text(["Zahlung", "119,00 €", "10.12.2026"])
    for weg in ("#hinweisKasten", "#zahlung .nachreichen", "#eigenbelegKasten", "#zahlung .belegquelle", "#keinBeleg"):
        await expect(seite.locator(weg)).to_be_hidden()
    await expect(seite.locator("#zahlung .suchfeld")).to_be_visible()
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    await seite.screenshot(path=str(tmp_path / "492.png"))
    await kasten.get_by_role("button", name="Ersetzen zurücknehmen", exact=True).click()
    await expect(seite.locator("#leisteText")).to_have_text("Wieder zugeordnet: verlaengerung-2026.pdf")
    assert zuordnung.Speicher(seite.m.bewegungen).lese()[1] == [("Z1", seite.shas[0])]
    await seite.locator("#rueckgaengig").click()
    await expect(zeile.locator(".marke")).to_have_text("Nicht gebucht")


async def test_beleg_loesen_macht_die_zahlung_wieder_offen(anhaenge_seite):
    seite = await _seite(anhaenge_seite, ersetzt=False)
    kasten = seite.locator("#zahlung .ohne-buchung")
    await kasten.get_by_role("button", name="Beleg lösen", exact=True).click()
    await expect(seite.locator("#leisteText")).to_have_text("Zuordnung gelöst: rechnung-alt.pdf. Die Zahlung ist wieder offen.")
    await expect(seite.locator("#zahlung .dkopf")).to_have_text("Zahlung ohne Beleg")
    await expect(kasten).to_have_count(0)
    await expect(seite.locator("#keinBeleg")).to_be_visible()
    await seite.locator("#rueckgaengig").click()
    await expect(kasten).to_be_visible()


async def test_zuordnen_nennt_die_folge_und_zeigt_die_zahlung_weiter(anhaenge_seite):
    # GIVEN eine Zahlung mit ungebuchtem Beleg / WHEN ein ebenso alter ihn ersetzt / THEN steht sie weiter in der Liste
    async def vorher(seite):
        await _vorher(ersetzt=False)(seite)

        class C:
            m = seite.m
        seite.zweiter = _beleg_167(C, "alt 2", "auch-alt.pdf", 11900, "2025-12-29", NAME)
    seite = await anhaenge_seite([], zahlungen=[zahlung("Z1", "2026-12-10", -11900, NAME, "Verlängerung")], vorher=vorher)
    await expect(seite.locator("#zahlungKopf b")).to_have_text("Zahlungen ohne gebuchten Beleg")
    kasten = seite.locator("#zahlung .vorschlaege")
    await expect(kasten).to_contain_text("„Zuordnen“ ersetzt den jetzigen Beleg {datei}. Er bleibt im Archiv.".replace("{datei}", "rechnung-alt.pdf"))
    await kasten.locator(".vorschlag").filter(has_text="auch-alt.pdf").get_by_role("button", name="Zuordnen", exact=True).click()
    await seite.get_by_role("button", name="Trotzdem zuordnen", exact=True).click()  # das Datum weicht ab
    await expect(seite.locator("#leisteText")).to_have_text("Beleg zugeordnet: auch-alt.pdf")
    await expect(seite.locator("#zahlungZeilen .zeile .marke")).to_have_text("Nicht gebucht")
    await expect(seite.locator("#zahlung .ohne-buchung .hinweis-datei span")).to_have_text("auch-alt.pdf")
    assert zuordnung.Speicher(seite.m.bewegungen).lese()[1] == [("Z1", seite.zweiter)]
    await seite.locator("#zahlung .ohne-buchung").get_by_role("button", name="Ersetzen zurücknehmen", exact=True).click()
    await seite.locator("#zahlung .ohne-buchung").get_by_role("button", name="Beleg lösen", exact=True).click()
    await expect(seite.locator("#zahlungKopf b")).to_have_text("Zahlungen ohne Beleg")


async def test_offene_zahlung_bleibt_sichtbar_wenn_ihr_neuer_beleg_nicht_gebucht_wird(anhaenge_seite):
    async def vorher(seite):
        class C:
            m = seite.m
        buchungsdaten(seite.m.buchungen_db, [])
        _beleg_167(C, "alt", "rechnung-alt.pdf", 11900, "2025-12-30", NAME)
    seite = await anhaenge_seite([], vorher=vorher, zahlungen=[
        zahlung("Z1", "2026-12-10", -11900, NAME, "Verlängerung"), zahlung("Z2", "2026-12-09", -500, "Andere GmbH", "x")])
    await seite.locator("#zahlungZeilen .zeile").filter(has_text=NAME).click()
    await seite.locator("#zahlung .vorschlag").get_by_role("button", name="Zuordnen", exact=True).click()
    await seite.get_by_role("button", name="Trotzdem zuordnen", exact=True).click()  # das Datum weicht ab
    await expect(seite.locator("#leisteText")).to_have_text("Beleg zugeordnet: rechnung-alt.pdf")
    await expect(seite.locator("#zahlungZeilen .zeile").filter(has_text=NAME).locator(".marke")).to_have_text("Nicht gebucht")
    await expect(seite.locator("#zahlungZeilen .zeile.gewaehlt")).to_contain_text("Andere GmbH")  # die nächste bleibt gewählt


async def test_uebergabe_fuehrt_zur_zahlung_mit_dem_ungebuchten_beleg(anhaenge_seite, tmp_path):
    # Zusammenspiel mit #491: Grund in der Übergabe, „Zahlung ansehen“ öffnet sie in den Aufgaben, danach zählt sie nicht mehr
    seite = await _seite(anhaenge_seite)
    await seite.get_by_role("link", name="Übergabe").click()
    await seite.locator("#uebergabe").get_by_text("4. Quartal 2026", exact=True).click()
    await seite.locator("#offenZeilen button[aria-expanded]").last.click()
    beleg = seite.locator(".offen-belege li")
    await expect(beleg).to_have_count(1)
    await expect(beleg).to_contain_text("Der Beleg liegt vor dem Starttag, BuHa bucht ihn nicht.")
    await expect(beleg.get_by_role("button", name="Als kein Beleg", exact=False)).to_have_count(0)
    await seite.screenshot(path=str(tmp_path / "492-uebergabe.png"))
    await beleg.get_by_role("button", name="Zahlung ansehen", exact=True).click()
    await seite.locator("#zahlung .ohne-buchung").get_by_role("button", name="Ersetzen zurücknehmen", exact=True).click()
    await expect(seite.locator("#leisteText")).to_have_text("Wieder zugeordnet: verlaengerung-2026.pdf")
