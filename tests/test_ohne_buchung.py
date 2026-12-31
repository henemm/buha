"""#492: Zahlungen mit Beleg, den kein Paket enthält, bleiben sichtbar (`ohne_buchung`, `uebergaben.bestand`)."""
from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import pytest

from belege import config, ohne_buchung, uebergaben, zuordnung
from belege.cli import main
from conftest import buchungsdaten, zahlung, zahlungen_anlegen
from test_cli import UEBERGABE_CONFIG, _quartal_bestand
from test_zuordnung import b

VON, BIS = date(2026, 10, 1), date(2026, 12, 31)
AB = "2026-10-01"


def _k(tmp_path, belege, paare, tage=None, vorschlaege=(), gedeckt=()):
    """Erfundene Zahlungen Z1, Z2 … (Tag je `tage`, sonst 20.10.2026) mit ihren Belegen."""
    pfad = tmp_path / "bewegungen.sqlite"
    zahlungen_anlegen(pfad, [zahlung(f, (tage or {}).get(f, "2026-10-20"), -11900) for f in sorted({p[0] for p in paare})])
    s = zuordnung.Speicher(pfad)
    s.speichere(dict(belege), [(f, sha, 11900, regel) for f, sha, regel in paare], "2026-10-21T05:00:00+00:00")
    s.decke([(f, "D-" + f, 11900, "name") for f in gedeckt], "2026-10-21T05:00:00+00:00")
    buchungsdaten(tmp_path / "buchungen.sqlite", [dict(sha256=s, konto=70001, gegenkonto=6805, betrag=11900,
                                                      datum="2026-10-05") for s in vorschlaege])
    return SimpleNamespace(zustand_pfad=tmp_path / "zustand.json", zuordnung_ab=AB)


def _gruende(k, von=VON, bis=BIS):
    return [(z["finom_id"], [(x["sha256"], x["grund"]) for x in z["belege"]]) for z in ohne_buchung.lies(k, von, bis)]


@pytest.mark.parametrize("beleg, grund", [
    (b("B1", datum="2025-10-05"), "Beleg vor dem Startdatum"),
    (b("B1", datum=None), "ohne Datum"),
    (b("B1", datum="2026-10-05", art="unbekannt"), "Art unbekannt"),
    (b("B1", datum="2026-10-05"), "Buchung folgt")])
def test_belegte_zahlung_ohne_buchung_mit_grund(tmp_path, beleg, grund):
    assert _gruende(_k(tmp_path, [beleg], [("Z1", "B1", "manuell")])) == [("Z1", [("B1", grund)])]


def test_beleg_ohne_gelesene_angaben_buchung_folgt(tmp_path):
    assert _gruende(_k(tmp_path, [], [("Z1", "B1", "manuell")])) == [("Z1", [("B1", "Buchung folgt")])]


def test_nicht_dabei_gebucht_gedeckt_geloest_oder_ausserhalb(tmp_path):
    alt = [b(f"B{i}", datum="2025-10-05") for i in range(1, 6)]
    k = _k(tmp_path, alt, [(f"Z{i}", f"B{i}", "manuell") for i in range(1, 6)], {"Z4": "2026-09-30", "Z5": "2027-01-01"},
           vorschlaege=["B1"], gedeckt=["Z2"])
    zuordnung.Speicher(tmp_path / "bewegungen.sqlite").stimmt_nicht("B3", "falsche_zahlung", "2026-10-22T05:00:00+00:00")
    assert _gruende(k) == []
    assert _gruende(k, date(2026, 7, 1), date(2026, 9, 30)) == []  # vor dem Startdatum gezahlt
    assert _gruende(k, date(2027, 1, 1), date(2027, 3, 31)) == [("Z5", [("B5", "Beleg vor dem Startdatum")])]


def test_mail_und_datei_nur_wenn_beide_fehlen_sammelzahlung_wenn_einer_fehlt(tmp_path):
    alt = [b(s, datum="2025-10-05") for s in ("M1", "M2", "S1")]
    k = _k(tmp_path, [*alt, b("D1", datum="2026-10-05"), b("S2", datum="2026-10-05")],
           [("Z1", "M1", "name"), ("Z1", "D1", "name"), ("Z2", "M2", "name"), ("Z3", "S1", "sammel"), ("Z3", "S2", "sammel")],
           vorschlaege=["D1", "S2"])
    assert _gruende(k) == [("Z2", [("M2", "Beleg vor dem Startdatum")]), ("Z3", [("S1", "Beleg vor dem Startdatum")])]


def test_schon_uebergeben_zaehlt_nicht(tmp_path):
    k = _k(tmp_path, [b("B1", datum="2025-10-05")], [("Z1", "B1", "manuell")])
    db = uebergaben._verbinde(tmp_path / "uebergaben.sqlite")
    db.execute("INSERT INTO uebergabe VALUES (1, '2026-Q4', 1, 'erst', 'x', 'x', 'x', 'x')")
    db.execute("INSERT INTO uebergabe_beleg (sha256, uebergabe) VALUES ('B1', 1)")
    db.close()
    assert _gruende(k) == []


def test_ohne_buchungen_oder_startdatum_nichts(tmp_path):
    k = _k(tmp_path, [b("B1", datum="2025-10-05")], [("Z1", "B1", "manuell")])
    k.zuordnung_ab = None
    assert _gruende(k) == []
    k.zuordnung_ab = AB
    (tmp_path / "buchungen.sqlite").unlink()
    assert _gruende(k) == [] and not (tmp_path / "buchungen.sqlite").exists()


def test_uebergabe_nennt_die_zahlung_offen_statt_sie_wegzulassen(tmp_path, capsys):
    """Ganzer Weg: Beleg mit altem Datum im Archiv, von Hand einer Zahlung des Quartals zugeordnet."""
    from belege.archiv import LokalesArchiv
    from belege.eingang.kern import nimm_auf

    cfg, shas = _quartal_bestand(tmp_path, config=UEBERGABE_CONFIG + f'[zuordnung]\nab = "{AB}"\n')
    sha = nimm_auf(LokalesArchiv(tmp_path / "archiv"), b"%PDF-1.4\n% erfunden: altes Jahr\n%%EOF\n", dateiname="vorjahr.pdf",
                   quelle="datei", index_pfad=tmp_path / "manifest.jsonl").eintrag.sha256
    zahlungen_anlegen(tmp_path / "bewegungen.sqlite", [zahlung("Z1", "2026-10-20", -11900)])
    zuordnung.Speicher(tmp_path / "bewegungen.sqlite").speichere(dict([b(sha, datum="2025-10-05")]), [(
        "Z1", sha, 11900, "manuell")], "2026-10-21T05:00:00+00:00")
    k = config.lade(tmp_path / "config.toml")
    offen = uebergaben.bestand(k, VON, BIS)[1]
    assert [o for o in offen if o["sha256"] == sha] == [{"sha256": sha, "dateiname": "vorjahr.pdf", "datum": "2026-10-20",
                                                        "betrag": 11900, "grund": "Beleg vor dem Startdatum", "finom_id": "Z1"}]
    assert uebergaben.uebersicht(k, "2026-4", "2026-12-31")["offen"]["andere"] == 1
    capsys.readouterr()
    assert main(cfg + ["datev-uebergabe", "--quartal", "2026-4"]) == 0
    assert "Beleg vor dem Startdatum: 1" in capsys.readouterr().out


def test_bestand_buchung_folgt_ohne_zahlung_und_jeder_beleg_einmal(tmp_path):
    belege = [b("B1", datum="2026-10-05"), b("B2", datum="2025-10-05")]
    k = _k(tmp_path, belege, [("Z1", "B1", "manuell"), ("Z2", "B2", "teil"), ("Z3", "B2", "teil")])
    k.index_pfad = tmp_path / "manifest.jsonl"
    offen = uebergaben.bestand(k, VON, BIS)[1]
    assert [(o["sha256"], o["grund"], o.get("finom_id")) for o in offen] == [
        ("B1", "Buchung folgt", None), ("B2", "Beleg vor dem Startdatum", "Z2")]


def test_lauf_traegt_alte_ersetzungen_nach(tmp_path, capsys):
    """`zuordnen` markiert vor #492 Ersetztes, damit es nicht mehr als offener Beleg zählt."""
    from belege.archiv import LokalesArchiv
    from belege.eingang.kern import nimm_auf

    (tmp_path / "config.toml").write_text(UEBERGABE_CONFIG, encoding="utf-8")
    alt, neu = (nimm_auf(LokalesArchiv(tmp_path / "archiv"), f"%PDF-1.4\n% erfunden: {n}\n%%EOF\n".encode(), dateiname=n,
                         quelle="datei", index_pfad=tmp_path / "manifest.jsonl").eintrag.sha256 for n in ("alt.pdf", "neu.pdf"))
    zahlungen_anlegen(tmp_path / "bewegungen.sqlite", [zahlung("Z1", "2026-10-20", -11900)])
    s = zuordnung.Speicher(tmp_path / "bewegungen.sqlite")
    s.speichere(dict([b(alt), b(neu)]), [("Z1", alt, 11900, "manuell")], "2026-10-21T05:00:00+00:00")
    zeit = "2026-10-22T05:00:00+00:00"
    s.stimmt_nicht(alt, "falsche_zahlung", zeit)  # so ersetzte #472
    assert s.nachreichen("Z1", neu, 11900, zeit, regel="manuell")
    assert zuordnung.lies_ersetzt(s.pfad) == {}
    assert main(["--config", str(tmp_path / "config.toml"), "zuordnen"]) == 0
    assert zuordnung.lies_ersetzt(s.pfad)[alt]["durch"] == neu
