"""#492 (ADR-0052): Weicht ein von Hand zugeordneter Beleg nach Datum oder Betrag klar von der Zahlung ab, fragt der Dienst
nach und schreibt ohne Bestätigung nichts. Alle Namen, Tage und Beträge sind erfunden."""
from decimal import Decimal

import pytest
from playwright.async_api import expect

from belege import abgleich, dienst, zuordnung
from belege.auslesen import Angaben
from belege.kurse import Kurse
from conftest import text_pdf, zahlung
from test_dienst import (_a167, _angaben_167, _beleg_167, _claude_206, _client_249, _entscheide_205, _hinweis_205, _nachreichen, _nummer_206,
                         _stand_167, _warte_206, _zuordnen, zahlungen_client)  # noqa: F401
from test_oberflaeche import KEIN_SEITLICHES_ROLLEN, anhaenge_seite, ergebnis_ablegen_208, hinweis_ablegen_208  # noqa: F401

NAME = "Beispiel Software GmbH"
OHNE = Kurse([])
USD = Kurse.aus_text("Date,USD\n2026-12-09,1.25\n")


def _was(zahltag="2026-12-10", gezahlt=-11900, kurse=OHNE, **angaben):
    a = Angaben(**{"datum": "2026-12-09", "brutto": Decimal("119.00"), "waehrung": "EUR", **angaben})
    r = abgleich.abweichung({"datum": zahltag, "betrag": gezahlt}, a, kurse)
    return r and r["was"]


@pytest.mark.parametrize("zahltag,belegtag,was", [
    ("2026-12-10", "2026-12-10", None), ("2026-12-10", "2025-12-09", "datum"),  # Rechnung vom Vorjahr
    ("2027-02-10", "2026-12-12", None), ("2027-02-11", "2026-12-12", "datum"),  # Jahreswechsel: 60 und 61 Tage
    ("2026-12-10", "2026-06-10", None), ("2026-12-11", "2026-06-10", "datum"),  # im selben Jahr: 183 und 184 Tage
    ("2026-06-10", "2026-12-11", "datum"), ("2026-12-10", None, None), ("2026-12-10", "unlesbar", None)])
def test_datum(zahltag, belegtag, was):
    assert _was(zahltag, datum=belegtag) == was


def test_leistungsdatum_wenn_das_datum_fehlt():
    assert _was(datum=None, leistungsdatum="2025-12-09") == "datum"


@pytest.mark.parametrize("gezahlt,was", [(-11900, None), (11900, None), (-11543, None), (-11542, "betrag"), (-11901, "betrag"),
                                         (-4000, None), (-4001, "betrag")])
def test_betrag_in_euro_gleich_skonto_oder_einzelpreis(gezahlt, was):
    assert _was(gezahlt=gezahlt, positionen=[Decimal("40.00"), Decimal("79.00")]) == was


@pytest.mark.parametrize("gezahlt,kurse,was", [
    (-9520, USD, None), (-9996, USD, None), (-9997, USD, "betrag"), (-9043, USD, "betrag"),  # EZB-Kurs ± 5 %
    (-9520, OHNE, None), (-12495, OHNE, None), (-12496, OHNE, "betrag")])  # ohne Kurs das Band
def test_betrag_in_fremdwaehrung(gezahlt, kurse, was):
    assert _was(gezahlt=gezahlt, kurse=kurse, waehrung="USD") == was


def test_unlesbares_wird_nicht_gemeldet_und_beides_genannt():
    assert _was(brutto=None) is None and _was(gezahlt=-5, waehrung="XYZ") is None
    assert _was(gezahlt=-9900, datum="2025-12-09") == "beides"


# ---- Dienst: ohne Bestätigung 409 und nichts geschrieben ----

async def _client(zahlungen_client, **kw):
    return await zahlungen_client([zahlung("Z1", "2026-12-10", -11900, NAME, "Verlängerung")], **kw)


async def _nur_mit_bestaetigung(c, senden, sha, was="beides", betrag=9900):
    """`senden(kopf)`: ohne und mit falscher Bestätigung 409 mit beiden Werten und unverändertem Stand, dann 200."""
    vorher = _stand_167(c)
    for kopf in ({}, {"X-Abweichung": "0" * 64}, {"X-Abweichung": sha}):
        antwort = await senden(kopf)
        assert antwort.status == 409, await antwort.text()
        daten = await antwort.json()
        kennung = daten["abweichung"].pop("bestaetigung")
        assert daten == {"fehler": "abweichung", "abweichung": {
            "was": was, "beleg": {"datum": "2025-12-09", "betrag": betrag, "waehrung": "EUR"},
            "zahlung": {"datum": "2026-12-10", "betrag": -11900}}}
        assert _stand_167(c) == vorher
    antwort = await senden({"X-Abweichung": kennung})
    assert antwort.status == 200, await antwort.text()
    assert zuordnung.Speicher(c.m.bewegungen).lese()[1] == [("Z1", sha)]


async def test_zuordnen_aus_dem_archiv(zahlungen_client):
    c = await _client(zahlungen_client)
    sha = _beleg_167(c, "Verlängerung 2025", "verlaengerung-2025.pdf", 9900, "2025-12-09", NAME)
    await _nur_mit_bestaetigung(c, lambda kopf: _zuordnen(c, "Z1", sha, kopf=kopf), sha)


async def test_zuordnen_eines_offenen_anhangs(zahlungen_client):
    c = await _client(zahlungen_client, anhaenge=[_a167("offen.pdf")])
    _angaben_167(c, "offen.pdf", 9900, "2025-12-09", NAME)
    sha = c.m.sha("offen.pdf")
    await _nur_mit_bestaetigung(c, lambda kopf: _zuordnen(c, "Z1", sha, kopf=kopf), sha)


def _rechnung(tag="09.12.2025", betrag="99,00"):
    return text_pdf([NAME, "Musterweg 1, 12345 Musterstadt", "Rechnung", "Rechnungsnummer: RE-2025-0815", f"Rechnungsdatum: {tag}",
                     "Leistung: Softwarelizenz", f"Gesamtbetrag {betrag} EUR"])


async def test_nachreichen_einer_datei(zahlungen_client):
    c = await _client(zahlungen_client)
    daten = _rechnung()
    await _nur_mit_bestaetigung(c, lambda kopf: _nachreichen(c, "Z1", daten, kopf=kopf), dienst.kern.sha256(daten))


async def test_bestaetigung_gilt_auch_wenn_der_link_die_rechnung_jedes_mal_neu_baut(zahlungen_client, monkeypatch):
    from belege.eingang import linkabruf

    abrufe = []

    def lade(*_, **__):
        abrufe.append(1)
        return linkabruf.Ergebnis(_rechnung() + b"\n%% Abruf %d" % len(abrufe), ".pdf", "")
    monkeypatch.setattr("conftest.abruf_249", lambda *_: lade)
    c = await _client_249(zahlungen_client, monkeypatch, "rechnung")
    erste = await _zuordnen(c, "Z1", c.h)
    assert erste.status == 409, await erste.text()
    kopf = {"X-Abweichung": (await erste.json())["abweichung"]["bestaetigung"]}
    zweite = await _zuordnen(c, "Z1", c.h, kopf=kopf)
    assert zweite.status == 200, await zweite.text()
    assert len(abrufe) == 2


async def test_bestaetigung_gilt_nur_fuer_diesen_beleg_und_diese_werte(zahlungen_client):
    c = await _client(zahlungen_client)
    a, b = (_beleg_167(c, f"alt {i}", f"alt-{i}.pdf", 9900, "2025-12-09", NAME) for i in (1, 2))
    kopf = {"X-Abweichung": (await (await _zuordnen(c, "Z1", a)).json())["abweichung"]["bestaetigung"]}
    assert (await _zuordnen(c, "Z1", b, kopf=kopf)).status == 409
    assert (await _zuordnen(c, "Z1", a, kopf=kopf)).status == 200


async def test_vorschlag_von_claude_bleibt_offen(zahlungen_client, monkeypatch):
    _claude_206(monkeypatch, lambda e: {"aktion": "zuordnen", "kandidat": _nummer_206(e, "offen.pdf"), "begruendung": "Name passt."})
    c = await _client(zahlungen_client, anhaenge=[_a167("offen.pdf")], hinweis={"claude": True})
    _angaben_167(c, "offen.pdf", 9900, "2025-12-09", NAME)
    assert (await _hinweis_205(c, "Z1", "Die Datei offen.pdf")).status == 200
    nr = (await _warte_206(c, "vorschlag"))[-1]["nr"]
    pfad = f"/api/zahlungen/Z1/hinweis/{nr}/uebernehmen"
    sha = c.m.sha("offen.pdf")
    await _nur_mit_bestaetigung(c, lambda kopf: c.post(pfad, headers={**c.kopf, "Origin": c.basis, **kopf}), sha)


async def test_passender_beleg_ohne_rueckfrage_und_pruefung_verhindert_nichts(zahlungen_client, monkeypatch):
    c = await _client(zahlungen_client)
    sha = _beleg_167(c, "Verlängerung 2026", "verlaengerung-2026.pdf", 11900, "2026-12-09", NAME)
    assert (await _zuordnen(c, "Z1", sha)).status == 200
    d = await _client(zahlungen_client)
    alt = _beleg_167(d, "Verlängerung 2025", "verlaengerung-2025.pdf", 9900, "2025-12-09", NAME)

    def kaputt(*_):
        raise RuntimeError("erfunden")
    monkeypatch.setattr(abgleich, "abweichung", kaputt)
    assert (await _zuordnen(d, "Z1", alt)).status == 200


# ---- Im Browser ----

async def _seite(anhaenge_seite, vorher=None, anhaenge=(), **kw):
    return await anhaenge_seite(list(anhaenge), zahlungen=[zahlung("Z1", "2026-12-10", -11900, NAME, "Verlängerung")], vorher=vorher, **kw)


async def _bestaetigen(seite, kasten, was="Datum und Betrag des Belegs passen nicht zur Zahlung."):
    await expect(kasten).to_have_count(1)
    await expect(kasten).to_contain_text(was)
    await expect(kasten.locator("dt, dd")).to_have_text(["Beleg", "99,00 €", "09.12.2025", "Zahlung", "119,00 €", "10.12.2026"])
    await expect(kasten).to_contain_text("Noch ist nichts zugeordnet.")
    assert await kasten.get_by_role("button").evaluate("""k => { const r = k.getBoundingClientRect();
        return k.contains(document.elementFromPoint(r.x + r.width / 2, r.bottom - 4)); }""")  # nichts liegt über dem Knopf
    assert zuordnung.Speicher(seite.m.bewegungen).lese()[1] == []
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    await kasten.get_by_role("button", name="Trotzdem zuordnen", exact=True).click()
    await expect(seite.locator("#leiste")).to_be_visible()
    await expect(kasten).to_have_count(0)
    assert len(zuordnung.Speicher(seite.m.bewegungen).lese()[1]) == 1


def _c(seite):
    class C:
        m = seite.m
    return C


@pytest.mark.parametrize("groesse", [(1440, 900), (390, 844)])
async def test_suchtreffer_erst_nach_trotzdem_zuordnen(anhaenge_seite, tmp_path, groesse):
    async def vorher(seite):
        _beleg_167(_c(seite), "Verlängerung 2025", "verlaengerung-2025.pdf", 9900, "2025-12-09", NAME)
    seite = await _seite(anhaenge_seite, vorher, groesse=groesse)
    await seite.locator("#zahlungZeilen .zeile").click()
    await seite.locator("#zahlung .suchfeld").fill("verlaengerung")
    zeile = seite.locator("#zahlung .suche-treffer .vorschlag")
    await zeile.get_by_role("button", name="Zuordnen", exact=True).click()
    await expect(seite.locator("#zahlung .suche-treffer .vorschlag + .abweichung")).to_be_visible()
    await seite.screenshot(path=str(tmp_path / "492-abweichung.png"))
    await _bestaetigen(seite, seite.locator(".abweichung"))


async def test_hochgeladene_datei_und_wechsel_der_datei(anhaenge_seite):
    seite = await _seite(anhaenge_seite)
    feld = seite.locator("#zahlung input[type=file]")
    for _ in range(2):  # eine andere Wahl nimmt die Rückfrage zur vorigen Datei weg
        await feld.set_input_files({"name": "alt.pdf", "mimeType": "application/pdf", "buffer": _rechnung()})
        await expect(seite.locator(".abweichung")).to_have_count(0)
        await seite.locator("#belegAblegen").click()
        await expect(seite.locator(".abweichung")).to_be_visible()
    await _bestaetigen(seite, seite.locator(".abweichung"))


async def test_vorschlag_von_claude_im_browser(anhaenge_seite):
    async def vorher(seite):
        _angaben_167(_c(seite), "offen.pdf", 9900, "2025-12-09", NAME)
        hinweis_ablegen_208(seite.m.bewegungen, "Z1", "Die Datei offen.pdf", regel=False)
        ergebnis_ablegen_208(seite.m.bewegungen, "Z1", "vorschlag", "Name passt.", {
            "aktion": "zuordnen", "sha256": seite.m.sha("offen.pdf"), "quelle": "anhang", "dateiname": "offen.pdf", "von": "claude",
            "modell": "sonnet"})
    seite = await _seite(anhaenge_seite, vorher, [_a167("offen.pdf")])
    await seite.locator("#reiterZahlungen").click()
    await seite.locator("#zahlungZeilen .zeile").click()
    await seite.locator("#hinweisKasten li.karte").get_by_role("button", name="Übernehmen", exact=True).click()
    await _bestaetigen(seite, seite.locator("#hinweisKasten li.karte .abweichung"))


async def test_zuordnen_vom_anhang_aus_und_wegwechseln(anhaenge_seite, tmp_path):
    async def vorher(seite):
        _angaben_167(_c(seite), "offen.pdf", 9900, "2025-12-09", NAME, nummer="RE-2025-0815")
    seite = await anhaenge_seite([_a167("offen.pdf"), _a167("zweiter.pdf")], vorher=vorher, zahlungen=[
        zahlung("Z1", "2026-12-10", -11900, NAME, "Rechnung RE-2025-0815")])
    zeile, kasten = seite.locator("#anhangZeilen .zeile"), seite.locator("#anhang .abweichung")
    await zeile.filter(has_text="offen.pdf").click()
    await expect(seite.locator("#archivierenFolge")).to_contain_text("119,00")  # der Hauptknopf ordnet der Zahlung zu
    await seite.locator("#archivieren").click()
    await expect(kasten).to_be_visible()
    await seite.screenshot(path=str(tmp_path / "492-anhang.png"))
    await zeile.filter(has_text="zweiter.pdf").click()
    await expect(kasten).to_have_count(0)
    await zeile.filter(has_text="offen.pdf").click()
    await expect(kasten).to_have_count(0)
    await seite.locator("#archivieren").click()
    await _bestaetigen(seite, kasten)
