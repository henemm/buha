"""#422: Von Hand zuordnen prüft auch die anderen Dateien derselben Rechnung: Mehr, als sie kostet, wird nie zugeordnet."""
from __future__ import annotations

import pytest

from belege import zuordnung
from test_stimmt_nicht import _db, _roh
from test_zuordnung import b, t

JETZT = "2026-12-29T08:00:00+00:00"


def _rechnung(tmp_path, brutto="80.00"):
    """Rechnung RE-2026-8 als Mail (B1) und Datei (B1b); Teilzahlung Z1 (50,00 €) hängt an B1; Z2 ist offen."""
    return _db(tmp_path, [t("Z1", -5000), t("Z2", -8000)],
               [b("B1", brutto, nummer="RE-2026-8"), b("B1b", brutto, nummer="RE-2026-8")], [("Z1", "B1", 5000, "teil")])


def test_ganze_zuordnung_ueber_die_zweite_fassung_wird_abgelehnt(tmp_path):
    s = _rechnung(tmp_path)
    vorher = _roh(s)
    with pytest.raises(zuordnung.ZuvielZugeordnet):
        s.nachreichen("Z2", "B1b", 8000, JETZT, regel="manuell")
    assert _roh(s) == vorher


def test_die_ablehnung_legt_nichts_ab(tmp_path):
    s = _rechnung(tmp_path)
    abgelegt = []
    with pytest.raises(zuordnung.ZuvielZugeordnet):
        s.nachreichen("Z2", "B1b", 8000, JETZT, ablegen=lambda: abgelegt.append(1), regel="manuell")
    assert abgelegt == []


def test_der_rest_der_rechnung_geht(tmp_path):
    s = _rechnung(tmp_path)
    assert s.nachreichen("Z2", "B1b", 3000, JETZT, regel="manuell") is True  # 50 + 30 = 80


def test_mehr_als_der_rest_geht_nicht(tmp_path):
    s = _rechnung(tmp_path)
    with pytest.raises(zuordnung.ZuvielZugeordnet):
        s.nachreichen("Z2", "B1b", 3001, JETZT, regel="manuell")


def test_mail_und_datei_an_derselben_zahlung_zaehlen_einmal(tmp_path):
    s = _db(tmp_path, [t("Z1", -5000), t("Z2", -3000)], [b(x, "80.00", nummer="RE-2026-8") for x in ("B1", "B1b", "B1c")],
            [("Z1", "B1", 5000, "teil"), ("Z1", "B1b", 5000, "teil")])
    assert s.nachreichen("Z2", "B1c", 3000, JETZT, regel="manuell") is True


def test_ohne_andere_zuordnung_aendert_sich_nichts(tmp_path):
    s = _db(tmp_path, [t("Z2", -9000)], [b("B1", "80.00", nummer="RE-2026-8")], [])
    assert s.nachreichen("Z2", "B1", 9000, JETZT, regel="manuell") is True  # allein höher gezahlt: wie bisher


def test_ohne_rechnungsbetrag_aendert_sich_nichts(tmp_path):
    s = _db(tmp_path, [t("Z1", -5000), t("Z2", -8000)],
            [b("B1", None, nummer="RE-2026-8"), b("B1b", None, nummer="RE-2026-8")], [("Z1", "B1", 5000, "teil")])
    assert s.nachreichen("Z2", "B1b", 8000, JETZT, regel="manuell") is True


def test_andere_rechnung_zaehlt_nicht(tmp_path):
    s = _db(tmp_path, [t("Z1", -5000), t("Z2", -8000)],
            [b("B1", "80.00", nummer="RE-2026-8"), b("B9", "80.00", nummer="RE-2026-9")], [("Z1", "B1", 5000, "teil")])
    assert s.nachreichen("Z2", "B9", 8000, JETZT, regel="manuell") is True
