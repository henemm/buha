"""#140: EZB-Referenzkurse (Spec docs/specs/fast/kursdifferenz-fremdwaehrung.md, AC-1, AC-2, AC-9).

Alle Kurse sind erfunden; die Datei hat nur den Aufbau der EZB-Datei `eurofxref-hist.csv` (neueste Zeile zuerst,
„N/A“ für einen fehlenden Kurs, Komma am Zeilenende). Kein Test geht ins Netz: der Download ist austauschbar.
"""
import os
import time
import urllib.error
from datetime import date
from decimal import Decimal

import pytest

from belege import kurse

MONTAG, DIENSTAG, MITTWOCH, DONNERSTAG, FREITAG = (date(2026, 11, 16 + i) for i in range(5))
# Dienstag fehlt ganz, Donnerstag hat für USD kein Kurs („N/A“); XAU hat nirgends einen Kurs
ERFUNDEN = ("Date,USD,JPY,XAU,\n"
            "2026-11-19,N/A,161.0000,N/A,\n"
            "2026-11-18,1.0900,160.5000,N/A,\n"
            "2026-11-16,1.0800,N/A,N/A,\n")
NEUER = ERFUNDEN.replace("Date,USD,JPY,XAU,\n", "Date,USD,JPY,XAU,\n2026-11-20,1.1000,162.0000,N/A,\n")


def _tabelle(text=ERFUNDEN) -> "kurse.Kurse":
    return kurse.Kurse.aus_text(text)


# ---- AC-1: Kurs des letzten Tages, der nicht nach dem Belegtag liegt ------------------------------------------

def test_140_ac1_kurs_am_tag_oder_am_letzten_tag_davor():
    """AC-1: Dienstag fehlt in der Datei: Kurs von Montag; Mittwoch: Kurs von Mittwoch."""
    t = _tabelle()
    assert t.kurs("USD", DIENSTAG) == Decimal("1.0800")
    assert t.kurs("USD", MITTWOCH) == Decimal("1.0900")
    assert t.kurs("USD", MONTAG) == Decimal("1.0800")


def test_140_ac1_na_zaehlt_als_fehlend_und_faellt_auf_den_tag_davor():
    """AC-1: „N/A“ am Donnerstag: Kurs von Mittwoch; JPY am Dienstag: Montag hat N/A, davor nichts: None."""
    t = _tabelle()
    assert t.kurs("USD", DONNERSTAG) == Decimal("1.0900")
    assert t.kurs("USD", FREITAG) == Decimal("1.0900")  # nach dem letzten Tag der Datei: der letzte Kurs davor
    assert t.kurs("JPY", DONNERSTAG) == Decimal("161.0000")
    assert t.kurs("JPY", DIENSTAG) is None


def test_140_ac1_ohne_kurs_none():
    """AC-1: Währung nicht in der Datei, nur „N/A“ oder Belegtag vor dem ersten Tag der Datei: None."""
    t = _tabelle()
    assert t.kurs("XYZ", MITTWOCH) is None
    assert t.kurs("XAU", MITTWOCH) is None
    assert t.kurs("USD", date(2026, 11, 15)) is None
    assert _tabelle("").kurs("USD", MITTWOCH) is None


# ---- AC-2: Euro-Betrag kaufmännisch auf ganze Cent ------------------------------------------------------------

def test_140_ac2_euro_betrag_kaufmaennisch_gerundet():
    """AC-2: USD 20,00 zum Kurs 1,0800 sind 18,52 € (18,5185…); genau halbe Cent runden auf."""
    assert kurse.in_euro(2000, Decimal("1.0800")) == 1852
    assert kurse.in_euro(5, Decimal("2.0000")) == 3  # 2,5 Cent: kaufmännisch 3, nicht 2
    assert kurse.in_euro(1, Decimal("2")) == 1
    assert kurse.in_euro(2000, Decimal("1.0900")) == 1835  # 18,3486…


# ---- AC-9: Nachladen nur, wenn nötig; Netzfehler bricht nichts ab ---------------------------------------------

class Download:
    """Austauschbarer Download: liefert `inhalt` oder wirft `fehler`; zählt die Aufrufe."""

    def __init__(self, inhalt: str = ERFUNDEN, fehler: Exception | None = None):
        self.inhalt, self.fehler, self.aufrufe = inhalt, fehler, 0

    def __call__(self) -> bytes:
        self.aufrufe += 1
        if self.fehler:
            raise self.fehler
        return self.inhalt.encode("utf-8")


def _alt(pfad, sekunden: int) -> None:
    stempel = time.time() - sekunden
    os.utime(pfad, (stempel, stempel))


def test_140_ac9_datei_fehlt_wird_geladen_und_abgelegt(tmp_path):
    pfad, holen = tmp_path / "ezb-kurse.csv", Download()
    t = kurse.lade(pfad, MITTWOCH, holen=holen)
    assert holen.aufrufe == 1 and pfad.read_text(encoding="utf-8") == ERFUNDEN
    assert t.kurs("USD", MITTWOCH) == Decimal("1.0900")


def test_140_ac9_datei_deckt_belegtag_ab_kein_download_auch_wenn_alt(tmp_path):
    pfad, holen = tmp_path / "ezb-kurse.csv", Download(NEUER)
    pfad.write_text(ERFUNDEN, encoding="utf-8")
    _alt(pfad, 3 * 24 * 3600)
    t = kurse.lade(pfad, DONNERSTAG, holen=holen)
    assert holen.aufrufe == 0 and pfad.read_text(encoding="utf-8") == ERFUNDEN
    assert t.kurs("USD", MITTWOCH) == Decimal("1.0900")


def test_140_ac9_belegtag_nicht_abgedeckt_aber_datei_juenger_als_eine_stunde_kein_download(tmp_path):
    pfad, holen = tmp_path / "ezb-kurse.csv", Download(NEUER)
    pfad.write_text(ERFUNDEN, encoding="utf-8")
    _alt(pfad, 10 * 60)
    t = kurse.lade(pfad, FREITAG, holen=holen)
    assert holen.aufrufe == 0 and t.kurs("USD", FREITAG) == Decimal("1.0900")


def test_140_ac9_belegtag_nicht_abgedeckt_und_datei_aelter_als_eine_stunde_wird_neu_geladen(tmp_path):
    pfad, holen = tmp_path / "ezb-kurse.csv", Download(NEUER)
    pfad.write_text(ERFUNDEN, encoding="utf-8")
    _alt(pfad, 2 * 3600)
    t = kurse.lade(pfad, FREITAG, holen=holen)
    assert holen.aufrufe == 1 and pfad.read_text(encoding="utf-8") == NEUER
    assert t.kurs("USD", FREITAG) == Decimal("1.1000")


@pytest.mark.parametrize("fehler", [urllib.error.URLError("erfunden: kein Netz"), TimeoutError("erfunden"),
                                    OSError("erfunden")])
def test_140_ac9_netzfehler_ohne_datei_kein_kurs_kein_abbruch(tmp_path, fehler):
    pfad, holen = tmp_path / "ezb-kurse.csv", Download(fehler=fehler)
    t = kurse.lade(pfad, MITTWOCH, holen=holen)
    assert holen.aufrufe == 1 and t.kurs("USD", MITTWOCH) is None
    assert not pfad.exists()


def test_140_ac9_netzfehler_mit_alter_datei_bleibt_sie_und_gilt_weiter(tmp_path):
    pfad, holen = tmp_path / "ezb-kurse.csv", Download(fehler=urllib.error.URLError("erfunden: kein Netz"))
    pfad.write_text(ERFUNDEN, encoding="utf-8")
    _alt(pfad, 2 * 3600)
    t = kurse.lade(pfad, FREITAG, holen=holen)
    assert holen.aufrufe == 1 and pfad.read_text(encoding="utf-8") == ERFUNDEN
    assert t.kurs("USD", FREITAG) == Decimal("1.0900")


def test_140_ac9_ohne_holen_gilt_der_austauschbare_download_des_moduls(tmp_path, monkeypatch):
    """`lade` ohne `holen` nutzt `kurse.herunterladen`; in Tests ersetzt, nie das Netz."""
    holen = Download()
    monkeypatch.setattr(kurse, "herunterladen", holen)
    t = kurse.lade(tmp_path / "ezb-kurse.csv", MITTWOCH)
    assert holen.aufrufe == 1 and t.kurs("USD", MITTWOCH) == Decimal("1.0900")


# ---- Befunde der Prüfung (Adversary) --------------------------------------------------------------------------

def test_140_f001_negatives_brutto_zaehlt_als_betrag():
    """F001: Ein negatives Brutto (Gutschrift) wird wie in buchungen und zuordnung als Betrag genommen."""
    from belege.auslesen import Angaben

    t = _tabelle()
    for brutto in ("20.00", "-20.00"):
        a = Angaben(art="gutschrift", waehrung="USD", brutto=Decimal(brutto), datum=MONTAG.isoformat())
        assert kurse.euro_betrag(t, a) == 1852


def test_140_f002_abgebrochene_antwort_bricht_nichts_ab(tmp_path):
    """F002 (AC-9): Eine abgebrochene HTTP-Antwort (IncompleteRead) gilt wie ein Netzfehler."""
    import http.client

    pfad, holen = tmp_path / "ezb-kurse.csv", Download(fehler=http.client.IncompleteRead(b"Date,USD"))
    t = kurse.lade(pfad, MITTWOCH, holen=holen)
    assert holen.aufrufe == 1 and t.kurs("USD", MITTWOCH) is None and not pfad.exists()
