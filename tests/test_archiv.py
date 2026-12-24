import json
import os

import pytest

from belege.archiv import LokalesArchiv, dokument_schluessel
from belege.eingang.kern import nimm_auf, soll_aufnehmen
from belege.manifest import baue_index, lese_index
from belege.pruefung import pruefe


@pytest.fixture
def archiv(tmp_path):
    return LokalesArchiv(tmp_path / "archiv")


def test_schreibe_nur_einmal(archiv):
    assert archiv.schreibe_neu("dokumente/abc", b"eins", "text/plain")
    assert not archiv.schreibe_neu("dokumente/abc", b"zwei", "text/plain")
    assert archiv.lese("dokumente/abc") == b"eins"
    modus = os.stat(archiv.wurzel / "dokumente/abc").st_mode
    assert not modus & 0o222, "Datei muss schreibgeschützt sein"
    assert list(archiv.liste("dokumente/")) == ["dokumente/abc"]


def test_ungueltiger_schluessel(archiv):
    with pytest.raises(ValueError):
        archiv.schreibe_neu("../aussen", b"x", "text/plain")


def test_aufnahme_und_dublette(archiv, tmp_path, zugferd_pdf):
    index = tmp_path / "manifest.jsonl"
    a = nimm_auf(archiv, zugferd_pdf, dateiname="re.pdf", quelle="datei", index_pfad=index)
    b = nimm_auf(archiv, zugferd_pdf, dateiname="kopie.pdf", quelle="gmail", index_pfad=index)
    assert a.neu and not b.neu
    assert b.eintrag.dateiname == "re.pdf", "die erste Herkunft bleibt maßgeblich"
    assert a.eintrag.erkennung["profil"] == "EN 16931"
    assert len(lese_index(index)) == 1
    meta = json.loads(archiv.lese(f"meta/{a.eintrag.sha256}.json"))
    assert meta["sha256"] == a.eintrag.sha256 and meta["schema"] == 1


def test_pruefung_erkennt_veraenderung(archiv, einfaches_pdf, zugferd_pdf):
    a = nimm_auf(archiv, einfaches_pdf, dateiname="a.pdf", quelle="datei")
    nimm_auf(archiv, zugferd_pdf, dateiname="b.pdf", quelle="datei")
    assert pruefe(archiv).ok
    pfad = archiv.wurzel / dokument_schluessel(a.eintrag.sha256)
    os.chmod(pfad, 0o644)
    pfad.write_bytes(b"manipuliert")
    b = pruefe(archiv)
    assert not b.ok
    assert any("verändert" in f for f in b.fehler)


def test_pruefung_meldet_dokument_ohne_meta(archiv):
    archiv.schreibe_neu("dokumente/" + "0" * 64, b"x", "text/plain")
    b = pruefe(archiv)
    assert b.ok and b.warnungen


def test_index_neu_aufbauen(archiv, tmp_path, einfaches_pdf, ubl_xml):
    index = tmp_path / "manifest.jsonl"
    nimm_auf(archiv, einfaches_pdf, dateiname="a.pdf", quelle="datei", index_pfad=index)
    nimm_auf(archiv, ubl_xml, dateiname="b.xml", quelle="datei", index_pfad=index)
    vorher = {e.sha256 for e in lese_index(index)}
    index.unlink()
    assert baue_index(archiv, index) == 2
    assert {e.sha256 for e in lese_index(index)} == vorher


def test_filter(logo_png, scan_jpg, einfaches_pdf):
    endungen = ["pdf", "jpg", "png", "xml"]
    assert not soll_aufnehmen("logo.png", logo_png, endungen, 30)[0]
    assert soll_aufnehmen("scan.jpg", scan_jpg, endungen, 30)[0]
    assert not soll_aufnehmen("einladung.ics", b"BEGIN:VCALENDAR", endungen, 30)[0]
    assert soll_aufnehmen("ohne_endung", einfaches_pdf, endungen, 30)[0]
    assert not soll_aufnehmen("leer.pdf", b"", endungen, 30)[0]
