"""#499: Liegt der zugeordnete Beleg mit gleicher Prüfsumme im DATEV-Bestand, ist die Zahlung von selbst erledigt: keine
Aufgabe, keine Buchung, nicht im Paket. Alle Namen, Tage und Beträge sind erfunden."""
from __future__ import annotations

import sqlite3
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from playwright.async_api import expect

from belege import config, ohne_buchung, uebergaben, zuordnung
from belege.archiv import LokalesArchiv
from belege.cli import main
from belege.eingang.kern import nimm_auf
from conftest import buchungsdaten, text_pdf, zahlung, zahlungen_anlegen
from test_cli import CONFIG, KONTOBLATT_96
from test_dienst import _aufgaben_171, _beleg_167, buchungen_client, zahlungen_client  # noqa: F401
from test_oberflaeche import anhaenge_seite  # noqa: F401
from test_ohne_buchung import _gruende, _k
from test_zuordnung import b

VON, BIS = date(2026, 10, 1), date(2026, 12, 31)
ZEIT = "2026-10-21T05:00:00+00:00"
NAME = "Beispiel Software GmbH"


def _rechnung(tag: str, betrag: str = "119,00", nr: str = "ERF-1") -> bytes:
    return text_pdf([NAME, "Erfundene Straße 1, 12345 Musterstadt", f"Rechnungsnummer: {nr}", f"Rechnungsdatum: {tag}",
                     f"1 Lizenz {betrag} €", "MwSt 19 %", f"Gesamtbetrag {betrag} €"])


def _lauf(tmp_path, im_archiv: bytes, bei_datev: bytes | None, einstellung='[erkennung]\nbestand = "bestand"\n'):
    """Archivbeleg an Z1 (01.10.2026) von Hand zugeordnet, dazu ein DATEV-Bestand; dann `zuordnen` und `kontieren`."""
    (tmp_path / "config.toml").write_text(CONFIG + einstellung + '[zuordnung]\nab = "2026-10-01"\n[kontierung]\nkontoblatt = '
                                          '"kontoblatt.csv"\n', encoding="utf-8")
    kopf = ("Konto;Beschriftung Konto;Datum;BU;Gegenkonto;Beschriftung Gegenkonto;Buchungstext;Belegfeld 1;Umsatz Soll;Umsatz Haben")
    (tmp_path / "kontoblatt.csv").write_bytes(("\n".join([kopf, *KONTOBLATT_96]) + "\n").encode("utf-8-sig"))
    (tmp_path / "bestand" / "2026").mkdir(parents=True)
    if bei_datev is not None:
        (tmp_path / "bestand" / "2026" / "anders benannt.pdf").write_bytes(bei_datev)
    sha = nimm_auf(LokalesArchiv(tmp_path / "archiv"), im_archiv, dateiname="fahrkarte.pdf", quelle="datei",
                   index_pfad=tmp_path / "manifest.jsonl").eintrag.sha256
    zahlungen_anlegen(tmp_path / "bewegungen.sqlite", [zahlung("Z1", "2026-10-01", -11900, NAME)])
    zuordnung.Speicher(tmp_path / "bewegungen.sqlite").speichere({}, [("Z1", sha, 11900, "manuell")], ZEIT)
    _befehle(tmp_path)
    return config.lade(tmp_path / "config.toml"), sha


def _befehle(tmp_path):
    for befehl in ("zuordnen", "kontieren"):
        assert main(["--config", str(tmp_path / "config.toml"), befehl]) == 0


def _vorschlaege(tmp_path) -> list[str]:
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    try:
        return [z[0] for z in db.execute("SELECT sha256 FROM vorschlag")]
    finally:
        db.close()


@pytest.mark.parametrize("tag", ["30.09.2026", "01.10.2026"])  # vor und ab dem Startdatum
def test_gleiche_datei_bei_datev_erledigt_die_zahlung_von_selbst(tmp_path, tag):
    k, _ = _lauf(tmp_path, _rechnung(tag), _rechnung(tag))
    assert ohne_buchung.lies(k, VON, BIS) == [] and _vorschlaege(tmp_path) == []
    assert uebergaben.bestand(k, VON, BIS)[:2] == ([], [])
    assert zuordnung.lies_datev_quartal(tmp_path / "bewegungen.sqlite", VON, BIS) == {"anzahl": 1, "einnahmen": 0, "ausgaben": 11900}
    _befehle(tmp_path)  # ein weiterer Lauf ändert nichts
    assert ohne_buchung.lies(k, VON, BIS) == [] and _vorschlaege(tmp_path) == []


def test_gleicher_betrag_andere_datei_bleibt_aufgabe(tmp_path):
    k, sha = _lauf(tmp_path, _rechnung("30.09.2026"), _rechnung("30.09.2026", nr="ERF-2"))
    [z] = ohne_buchung.lies(k, VON, BIS)
    assert (z["finom_id"], z["belege"]) == ("Z1", [{"sha256": sha, "grund": "Beleg vor dem Startdatum"}])
    assert zuordnung.lies_datev_quartal(tmp_path / "bewegungen.sqlite", VON, BIS)["anzahl"] == 0


def test_andere_datei_ab_dem_startdatum_wird_gebucht(tmp_path):
    k, sha = _lauf(tmp_path, _rechnung("01.10.2026"), _rechnung("01.10.2026", nr="ERF-2"))
    assert _vorschlaege(tmp_path) == [sha]


def test_leerer_bestandsordner_bucht_nicht_nachtraeglich_doppelt(tmp_path):
    k, _ = _lauf(tmp_path, _rechnung("01.10.2026"), _rechnung("01.10.2026"))
    (tmp_path / "bestand" / "2026" / "anders benannt.pdf").unlink()
    _befehle(tmp_path)
    assert ohne_buchung.lies(k, VON, BIS) == [] and _vorschlaege(tmp_path) == []


@pytest.mark.parametrize("regel, tag, erledigt", [("name", "2026-09-01", False), ("name", "2026-09-30", True),
                                                  ("zahlungsdienst", "2026-09-01", False), ("recherche", "2026-09-01", False),
                                                  ("zahlungsdienst", "2026-09-30", True), ("sammel-name", "2026-09-01", False),
                                                  ("nummer", "2026-09-01", True), ("manuell", "2026-09-01", True)])
def test_rechnung_des_vormonats_erledigt_die_zahlung_nicht(tmp_path, regel, tag, erledigt):
    """Ohne Rechnungsnummer oder Handgriff gefunden: Die Rechnung dieses Monats fehlt womöglich noch. Rechnungsnummer oder Handgriff genügen."""
    k, _ = _mit_bestand(tmp_path, [b("B1", datum=tag)], [("Z1", "B1", regel)], bestand=["B1"])
    assert _gruende(k) == ([] if erledigt else [("Z1", [("B1", "Beleg vor dem Startdatum")])])


def test_datei_bei_datev_die_nicht_passt_kommt_nicht_noch_einmal_ins_paket(tmp_path):
    k, sha = _lauf(tmp_path, _rechnung("15.10.2026", "99,00"), _rechnung("15.10.2026", "99,00"))
    gebucht, offen, _ = uebergaben.bestand(k, VON, BIS)
    assert gebucht == [] and [(o["sha256"], o["grund"]) for o in offen] == [(sha, uebergaben.UNKLAR_DATEV)]


def test_rechnung_des_folgemonats_erledigt_die_zahlung_nicht(tmp_path):
    k, doppel = _mit_bestand(tmp_path, [b("B1", datum="2026-11-15")], [("Z1", "B1", "frueh")], bestand=["B1"])
    assert doppel() == (set(), set()) and zuordnung.lies_bei_datev(tmp_path / "bewegungen.sqlite") == (set(), {"B1"})


def test_geloester_beleg_bei_datev_kommt_nicht_ins_paket(tmp_path):
    k, sha = _lauf(tmp_path, _rechnung("01.10.2026"), _rechnung("01.10.2026"))
    zuordnung.Speicher(tmp_path / "bewegungen.sqlite").stimmt_nicht(sha, "falsche_zahlung", ZEIT)
    _befehle(tmp_path)
    gebucht, offen, _ = uebergaben.bestand(k, VON, BIS)
    assert gebucht == [] and [(o["sha256"], o["grund"]) for o in offen] == [(sha, uebergaben.UNKLAR_DATEV)]
    assert [z["finom_id"] for z in zuordnung.lies_offene_zahlungen(tmp_path / "bewegungen.sqlite", "2026-10-01", "2026-12-31")] == ["Z1"]


def test_weniger_bezahlt_ist_kein_trinkgeld(tmp_path):
    k, _ = _mit_bestand(tmp_path, [b("B1", "150.00", datum="2026-09-30")], [("Z1", "B1", "nachgereicht")], bestand=["B1"])
    assert _gruende(k) == [("Z1", [("B1", "Beleg vor dem Startdatum")])]


def test_kleiner_beleg_am_selben_tag_erledigt_keine_grosse_zahlung(tmp_path):
    k, _ = _mit_bestand(tmp_path, [b("B1", "5.00", datum="2026-09-30")], [("Z1", "B1", "manuell")], bestand=["B1"])
    assert _gruende(k) == [("Z1", [("B1", "Beleg vor dem Startdatum")])]


def test_ohne_eingestellten_bestand_bleibt_alles_wie_bisher(tmp_path):
    k, _ = _lauf(tmp_path, _rechnung("30.09.2026"), _rechnung("30.09.2026"), einstellung="")
    assert [z["finom_id"] for z in ohne_buchung.lies(k, VON, BIS)] == ["Z1"]


def test_von_buha_uebergebenes_gilt_nicht_als_frueher_gebucht(tmp_path):
    """Kommt eine Datei erst durch BuHas Übergabe zu DATEV, darf die Nachlieferung sie nicht als doppelt melden."""
    k, sha = _lauf(tmp_path, _rechnung("01.10.2026"), None)
    db = uebergaben._verbinde(tmp_path / "uebergaben.sqlite")
    db.execute("INSERT INTO uebergabe VALUES (1, '2026-Q4', 1, 'erst', 'x', 'x', 'x', 'x')")
    db.execute("INSERT INTO uebergabe_beleg (sha256, uebergabe) VALUES (?, 1)", (sha,))
    db.close()
    (tmp_path / "bestand" / "2026" / "zurueck.pdf").write_bytes(_rechnung("01.10.2026"))
    _befehle(tmp_path)
    assert zuordnung.lies_datev_doppel(tmp_path / "bewegungen.sqlite") == (set(), set()) and _vorschlaege(tmp_path) == [sha]


def _mit_bestand(tmp_path, *args, bestand=(), **kw):
    k = _k(tmp_path, *args, **kw)
    zuordnung.Speicher(tmp_path / "bewegungen.sqlite").merke_bestand(bestand)
    return k, lambda: zuordnung.lies_datev_doppel(tmp_path / "bewegungen.sqlite")


def test_sammelzahlung_nur_der_beleg_bei_datev_faellt_weg(tmp_path):
    alt = [b(s, datum="2026-09-30") for s in ("S1", "S2")]
    k, doppel = _mit_bestand(tmp_path, alt, [("Z1", "S1", "sammel"), ("Z1", "S2", "sammel")], bestand=["S1"])
    assert _gruende(k) == [("Z1", [("S2", "Beleg vor dem Startdatum")])] and doppel() == ({"S1"}, set())
    assert zuordnung.lies_datev_quartal(tmp_path / "bewegungen.sqlite", VON, BIS)["anzahl"] == 0
    zuordnung.Speicher(tmp_path / "bewegungen.sqlite").merke_bestand(["S1", "S2"])
    assert _gruende(k) == [] and doppel() == ({"S1", "S2"}, set())
    assert zuordnung.lies_datev_quartal(tmp_path / "bewegungen.sqlite", VON, BIS)["anzahl"] == 1


def test_mail_derselben_rechnung_und_raten_sind_miterledigt(tmp_path):
    k, doppel = _mit_bestand(tmp_path, [b(s, datum="2026-09-30") for s in ("M1", "D1", "T1")], [
        ("Z1", "M1", "name"), ("Z1", "D1", "name"), ("Z2", "T1", "teil"), ("Z3", "T1", "teil")], bestand=["D1", "T1"])
    assert _gruende(k) == [] and doppel() == ({"M1", "D1", "T1"}, set())
    assert zuordnung.lies_datev_quartal(tmp_path / "bewegungen.sqlite", VON, BIS)["anzahl"] == 3


def test_nach_dem_loesen_ist_die_zahlung_wieder_offen(tmp_path):
    k, doppel = _mit_bestand(tmp_path, [b("B1", datum="2026-09-30")], [("Z1", "B1", "manuell")], bestand=["B1"])
    assert zuordnung.Speicher(tmp_path / "bewegungen.sqlite").stimmt_nicht("B1", "falsche_zahlung", ZEIT) == ["Z1"]
    assert doppel() == (set(), set())
    assert [z["finom_id"] for z in zuordnung.lies_offene_zahlungen(tmp_path / "bewegungen.sqlite", "2026-10-01", "2026-12-31")] == ["Z1"]


async def test_aufgabe_verschwindet_auch_fuer_bestehende_zuordnungen(zahlungen_client):  # noqa: F811
    c = await zahlungen_client([zahlung("Z1", "2026-01-05", -11900, NAME)])
    buchungsdaten(c.m.buchungen_db, [])
    sha = _beleg_167(c, "Fahrkarte", "fahrkarte.pdf", 11900, "2025-12-30", NAME, zugeordnet_an="Z1")
    assert [z["finom_id"] for z in (await _aufgaben_171(c))["zahlungen"]] == ["Z1"]
    zuordnung.Speicher(c.m.bewegungen).merke_bestand([sha])
    assert (await _aufgaben_171(c))["zahlungen"] == []


@pytest.mark.parametrize("beleg", [b("B1", datum="2025-10-05"), b("B1", "99.00", datum="2026-09-30"),
                                   b("B1", "99.00", datum=None)])
def test_falscher_beleg_bei_datev_erledigt_die_zahlung_nicht(tmp_path, beleg):
    """Hängt die Rechnung des Vorjahrs an der Zahlung, liegt sie womöglich bei DATEV, die richtige Ausgabe aber nicht."""
    k, doppel = _mit_bestand(tmp_path, [beleg], [("Z1", "B1", "manuell")], bestand=["B1"])
    grund = "Beleg vor dem Startdatum" if beleg[1].datum else "ohne Datum"
    assert _gruende(k) == [("Z1", [("B1", grund)])] and doppel() == (set(), set())


@pytest.mark.parametrize("regel, erledigt", [("recherche", False), ("name", False), ("manuell", True), ("nummer", True)])
@pytest.mark.parametrize("betrag, waehrung", [(None, "EUR"), ("10.00", "XYZ")])
def test_nicht_pruefbarer_betrag_genuegt_nur_mit_nummer_oder_handgriff(tmp_path, betrag, waehrung, regel, erledigt):
    sha, a = b("B1", datum="2026-09-30")
    a = replace(a, brutto=None if betrag is None else Decimal(betrag), waehrung=waehrung)
    _, doppel = _mit_bestand(tmp_path, [(sha, a)], [("Z1", "B1", regel)], bestand=["B1"])
    assert doppel() == (({"B1"} if erledigt else set()), set())


def test_anleitung_verspricht_keine_nachlieferung_fuer_belege_die_bei_datev_liegen():
    offen = [{"sha256": "B1", "grund": uebergaben.UNKLAR_DATEV}, {"sha256": "B2", "grund": "ohne Konto"}]
    assert uebergaben.folgt_noch(offen) == 1


def test_gleicher_tag_mit_trinkgeld_ist_erledigt(tmp_path):
    k, doppel = _mit_bestand(tmp_path, [b("B1", "105.00", datum="2026-10-19")], [("Z1", "B1", "nachgereicht")], bestand=["B1"])
    assert _gruende(k) == [] and doppel() == ({"B1"}, set())


def test_datei_deckt_bei_datev_schon_eine_andere_zahlung(tmp_path):
    k, doppel = _mit_bestand(tmp_path, [b("B1", datum="2026-09-30")], [("Z1", "B1", "manuell")], bestand=["B1"])
    zuordnung.Speicher(tmp_path / "bewegungen.sqlite").decke([("Z9", "B1", 11900, "name")], ZEIT)
    assert _gruende(k) == [("Z1", [("B1", "Beleg vor dem Startdatum")])] and doppel() == (set(), set())


def test_beleg_an_zwei_zahlungen_passt_nur_zu_einer(tmp_path):
    k, doppel = _mit_bestand(tmp_path, [b("B1", datum="2026-09-30")], [("Z1", "B1", "teil"), ("Z2", "B1", "teil")],
                             tage={"Z2": "2027-06-20"}, bestand=["B1"])
    assert _gruende(k, VON, date(2027, 6, 30)) == [(f, [("B1", "Beleg vor dem Startdatum")]) for f in ("Z1", "Z2")]
    assert doppel() == (set(), set())


@pytest.mark.parametrize("groesse", [(1440, 900), (390, 844)])
async def test_im_browser_bleibt_nur_die_zahlung_ohne_datei_bei_datev(anhaenge_seite, tmp_path, groesse):  # noqa: F811
    async def vorher(seite):
        class C:
            m = seite.m
        buchungsdaten(seite.m.buchungen_db, [])
        seite.shas = [_beleg_167(C, n, f"{n}.pdf", 11900, "2025-12-30", NAME, zugeordnet_an=z) for n, z in (("alt", "Z1"), ("neu", "Z2"))]

    seite = await anhaenge_seite([], zahlungen=[zahlung("Z1", "2026-01-05", -11900, "Muster Bahn AG"),
                                                zahlung("Z2", "2026-01-06", -11900, NAME)], vorher=vorher, groesse=groesse)
    zeilen = seite.locator("#zahlungZeilen .zeile")
    await expect(zeilen).to_have_count(2)
    await seite.screenshot(path=str(tmp_path / "499-vorher.png"))
    zuordnung.Speicher(seite.m.bewegungen).merke_bestand([seite.shas[0]])  # wie nach dem täglichen Lauf
    await seite.reload()
    await expect(zeilen).to_have_count(1)
    await expect(zeilen).to_contain_text(NAME)
    await seite.screenshot(path=str(tmp_path / "499-nachher.png"))
