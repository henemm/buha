"""#370: Die Glas-Leiste unten schwebt über der Seite (ADR-0024, BED-10). Der Inhalt reicht bis an den unteren
Fensterrand und rollt unter der Leiste durch; das letzte Element jeder Ansicht lässt sich ganz über die Leiste rollen.
Alle Daten sind erfunden."""
import json

import pytest
from playwright.async_api import expect

from test_oberflaeche import (BREIT, HANDY, anhaenge_seite, anhang_zeilen, aufgaben_reiter,  # noqa: F401 – Fixtures
                              bild_buchung, buchungen_beispiel, oeffne_pruefen, pruef_seite, viele_anhaenge,
                              viele_zahlungen, zahlung_zeilen)

GROESSEN = pytest.mark.parametrize("groesse", [BREIT, HANDY], ids=["desktop", "handy"])


async def unter_der_leiste(seite, bereich):
    """Was liegt am unteren Fensterrand (4 px über der Kante, unterhalb der Leiste) in der Mitte von `bereich`?
    True, wenn es Inhalt des Bereichs ist und nicht der leere Hintergrund der Seite."""
    return await seite.evaluate("""s => { const b = document.querySelector(s), r = b.getBoundingClientRect();
        const t = document.elementFromPoint(r.left + r.width / 2, innerHeight - 4);
        return t !== null && b.contains(t); }""", bereich)


async def ueber_der_leiste(seite, ort):
    """Unterkante von `ort` liegt über der Oberkante der Glas-Leiste."""
    box, nav = await ort.bounding_box(), await seite.locator("#nav").bounding_box()
    return box is not None and box["y"] + box["height"] <= nav["y"] + 0.5


async def ganz_nach_unten(seite, bereich):
    await seite.evaluate("s => { scrollTo(0, document.scrollingElement.scrollHeight); "
                         "const b = document.querySelector(s); b.scrollTop = b.scrollHeight; }", bereich)
    await seite.wait_for_timeout(100)


@GROESSEN
async def test_370_anhaenge_reichen_bis_zum_rand_und_rollen_ganz_ueber_die_leiste(anhaenge_seite, groesse):
    # GIVEN viele offene Anhänge, die Liste ist länger als das Fenster
    seite = await anhaenge_seite(viele_anhaenge(25), groesse=groesse)
    await expect(anhang_zeilen(seite)).to_have_count(25)
    # THEN reicht die Liste bis an den unteren Fensterrand, unter der Leiste liegt Inhalt, kein leerer Streifen
    assert await unter_der_leiste(seite, "#anhangListe")
    # WHEN die Liste ganz nach unten gerollt wird THEN steht die letzte Zeile ganz über der Leiste
    await ganz_nach_unten(seite, "#anhangListe")
    assert await ueber_der_leiste(seite, anhang_zeilen(seite).last)


async def test_370_anhang_detail_reicht_bis_zum_rand_knoepfe_ueber_der_leiste(anhaenge_seite):
    # GIVEN Desktop, ein offener Anhang, dessen Detail länger ist als die Spalte
    seite = await anhaenge_seite(viele_anhaenge(25), zahlungen=viele_zahlungen(6))
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Firma 00")
    assert await seite.evaluate("(d => d.scrollHeight > d.clientHeight + 1)(document.querySelector('#anhang'))")
    # THEN läuft das Detail bis an den Fensterrand, die klebende Knopfreihe steht über der Leiste
    assert await unter_der_leiste(seite, "#anhang")
    assert await ueber_der_leiste(seite, seite.locator("#entscheiden"))
    # WHEN ganz nach unten gerollt THEN sind Knopfreihe und letztes Element ganz über der Leiste
    await ganz_nach_unten(seite, "#anhang")
    assert await ueber_der_leiste(seite, seite.locator("#entscheiden"))
    letztes = seite.locator("#anhang > :not([hidden]):not(#entscheiden):not(#frage)").last
    assert await ueber_der_leiste(seite, letztes)


@GROESSEN
async def test_370_zahlungen_reichen_bis_zum_rand_und_rollen_ganz_ueber_die_leiste(anhaenge_seite, groesse):
    # GIVEN viele Zahlungen ohne Beleg, Reiter „Zahlungen“
    seite = await anhaenge_seite([], groesse=groesse, zahlungen=viele_zahlungen(20))
    await aufgaben_reiter(seite, "Zahlungen").click()
    await expect(zahlung_zeilen(seite)).to_have_count(20)
    assert await unter_der_leiste(seite, "#anhangListe")
    await ganz_nach_unten(seite, "#anhangListe")
    assert await ueber_der_leiste(seite, zahlung_zeilen(seite).last)
    if groesse == BREIT:
        assert await unter_der_leiste(seite, "#zahlung") or not await seite.evaluate(
            "(d => d.scrollHeight > d.clientHeight + 1)(document.querySelector('#zahlung'))")
        await ganz_nach_unten(seite, "#zahlung")
        assert await ueber_der_leiste(seite, seite.locator("#zahlung > :not([hidden])").last)


@GROESSEN
async def test_370_pruefen_belegvorschau_reicht_bis_zum_rand_beleg_ganz_ueber_die_leiste(pruef_seite, groesse):
    # GIVEN Buchungen zum Prüfen, ein langer Bildbeleg (in jedem Browser gleich dargestellt)
    seite = await pruef_seite([bild_buchung(datum="2026-12-27")] + buchungen_beispiel(), groesse=groesse)
    await oeffne_pruefen(seite)
    bild = seite.locator("#pruefFlaeche img.vorschau")
    await expect(bild).to_be_visible()
    await bild.evaluate("i => i.decode()")
    # THEN reicht die Belegvorschau bis an den Fensterrand (Desktop; am Handy rollt die Seite)
    if groesse == BREIT:
        assert await unter_der_leiste(seite, "#pruefFlaeche")
    else:  # oben auf der Seite: „Stimmt so“ hat den Fokus und rollt sie sonst ans Ende
        await seite.evaluate("scrollTo(0, 0)")
        assert await unter_der_leiste(seite, "#pruefen")
    # WHEN Vorschau und Seite ganz nach unten gerollt THEN liegt das Bild und die rechte Spalte ganz über der Leiste
    await ganz_nach_unten(seite, "#pruefFlaeche")
    assert await ueber_der_leiste(seite, bild)
    await ganz_nach_unten(seite, ".seite-rechts")
    assert await ueber_der_leiste(seite, seite.locator(".seite-rechts > :not([hidden])").last)


async def test_370_pruefen_pdf_vorschau_reicht_bis_zum_rand(pruef_seite):
    # GIVEN Desktop, ein PDF-Beleg: der Rahmen nutzt die volle Höhe (#436), die Leiste schwebt darüber
    seite = await pruef_seite()
    await oeffne_pruefen(seite)
    rahmen = seite.locator("#pruefFlaeche .vorschau")
    await expect(rahmen).to_be_attached()
    assert await unter_der_leiste(seite, "#pruefFlaeche")
    box = await rahmen.bounding_box()
    assert box["y"] + box["height"] >= 900 - 1


@GROESSEN
async def test_432_meldung_am_anhang_ist_ganz_lesbar_nicht_unter_knoepfen_und_leiste(anhaenge_seite, groesse):
    # GIVEN ein offener Anhang, die Seite ist nicht gerollt
    seite = await anhaenge_seite(viele_anhaenge(3), groesse=groesse)
    if groesse == HANDY:  # am Handy steht erst die Liste, das Detail öffnet die Zeile
        await anhang_zeilen(seite).first.click()
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Firma 00")
    # WHEN das Archivieren mit abgelaufenem Rechnungslink scheitert (lange Meldung am Anhang)
    async def abgelaufen(route):
        await route.fulfill(status=422, content_type="application/json", body=json.dumps(
            {"fehler": "link", "grund": "Rechnungslink abgelaufen, beim Anbieter neu anfordern. Lade die Rechnung selbst herunter und reiche sie nach."}))
    await seite.route("**/api/aufgaben/*/archivieren", abgelaufen)
    await seite.locator("#archivieren").click()
    await expect(seite.locator("#anhangMeldung")).to_be_visible()
    await seite.wait_for_timeout(400)
    # THEN liegt die Meldung weder unter der Knopfreihe noch unter der Leiste
    m, k = await seite.locator("#anhangMeldung").bounding_box(), await seite.locator("#entscheiden").bounding_box()
    assert await ueber_der_leiste(seite, seite.locator("#anhangMeldung"))
    assert m["y"] + m["height"] <= k["y"] + 0.5


async def test_436_belegflaeche_reicht_bis_zum_fensterrand(pruef_seite):
    # GIVEN Desktop, eine Buchung zum Prüfen mit Beleg
    seite = await pruef_seite()
    await oeffne_pruefen(seite)
    # THEN endet die Belegfläche am unteren Fensterrand, kein dunkler Streifen darunter, die Seite rollt nicht
    unten = await seite.evaluate("(() => { const r = document.querySelector('#pruefFlaeche').getBoundingClientRect();"
                                 " return [r.bottom, innerHeight, document.scrollingElement.scrollHeight]; })()")
    assert unten[0] >= unten[1] - 1, unten
    assert unten[2] <= unten[1] + 1, unten
    # AND die rechte Spalte rollt für sich und lässt ihren letzten Knopf über die Leiste
    assert await unter_der_leiste(seite, "#pruefFlaeche")
    await ganz_nach_unten(seite, ".seite-rechts")
    assert await ueber_der_leiste(seite, seite.locator(".seite-rechts > :not([hidden])").last)




async def test_452_leiste_verdeckt_die_belegflaeche_nicht(pruef_seite):
    # GIVEN Desktop, eine Buchung zum Prüfen mit Beleg (der PDF-Rahmen lässt sich nicht mit Innenabstand versehen)
    seite = await pruef_seite()
    await oeffne_pruefen(seite)
    flaeche, nav = await seite.locator("#pruefFlaeche").bounding_box(), await seite.locator("#nav").bounding_box()
    # THEN reicht die Belegfläche weiter bis zum Fensterrand, und die Leiste liegt nicht über ihr
    assert flaeche["y"] + flaeche["height"] >= 900 - 1
    assert nav["x"] >= flaeche["x"] + flaeche["width"] - 0.5, (nav, flaeche)
    # AND die Leiste bleibt vollständig im Fenster, über der rechten Spalte
    assert nav["x"] + nav["width"] <= 1440 + 0.5
    rechts = await seite.locator(".seite-rechts").bounding_box()
    assert nav["x"] >= rechts["x"] - 0.5


@pytest.mark.parametrize("groesse", [(1440, 900), (1280, 640)], ids=["hoch", "niedrig"])
async def test_452_knoepfe_stimmt_ueber_der_leiste_nach_dem_rollen(pruef_seite, groesse):
    # GIVEN Desktop, eine Buchung zum Prüfen; die Leiste sitzt über der rechten Spalte
    seite = await pruef_seite(groesse=groesse)
    await oeffne_pruefen(seite)
    # WHEN die rechte Spalte ganz nach unten gerollt wird
    await ganz_nach_unten(seite, ".seite-rechts")
    # THEN sind „Stimmt so“ und „Stimmt nicht“ nicht von der Leiste verdeckt, und die Belegfläche bleibt frei
    assert await ueber_der_leiste(seite, seite.locator("#stimmt"))
    assert await ueber_der_leiste(seite, seite.locator("#stimmtNicht"))
    nav, flaeche = await seite.locator("#nav").bounding_box(), await seite.locator("#pruefFlaeche").bounding_box()
    assert nav["x"] >= flaeche["x"] + flaeche["width"] - 0.5
    assert flaeche["y"] + flaeche["height"] >= groesse[1] - 1


async def test_477_vorschlag_im_hinweis_liegt_frei_ueber_knopfreihe_und_leiste(anhaenge_seite):
    # GIVEN Desktop, ein offener Anhang mit langem Hinweis samt Vorschlag; das Detail steht oben, die Karte reicht unter die Leisten
    from test_oberflaeche import ZUORD_215, kasten_knopf_208, seite_215, zahlungen_167
    seite = await seite_215(anhaenge_seite, ("scan-auftrag-118.pdf", ZUORD_215), zahlungen=zahlungen_167() + viele_zahlungen(8))
    ja = kasten_knopf_208(seite, "Übernehmen")
    await expect(ja).to_be_visible()
    await seite.wait_for_timeout(500)
    # THEN liegt „Übernehmen“ ganz über Knopfreihe und Leiste, und keine feste Leiste überdeckt seine Mitte
    box, reihe = await ja.bounding_box(), await seite.locator("#entscheiden").bounding_box()
    assert await ueber_der_leiste(seite, ja)
    assert box["y"] + box["height"] <= reihe["y"] + 0.5, (box, reihe)
    assert await seite.evaluate("""() => { const b = [...document.querySelectorAll('#hinweisKasten button')]
        .find(e => e.textContent.trim() === 'Übernehmen'), r = b.getBoundingClientRect();
        return document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2) === b; }""")
