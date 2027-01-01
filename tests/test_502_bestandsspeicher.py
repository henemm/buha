"""#502: Der DATEV-Bestand wird je Datei nur einmal ausgelesen; das Ergebnis bleibt dasselbe wie beim vollen Auslesen."""
import sqlite3

import pytest
from conftest import text_pdf

from belege import auslesen, bestandsspeicher, erkennung, recherche, zuordnung
from belege.cli import main

REGELN = erkennung.Regeln(empfaenger=["Muster Firma"])
ZEILEN = ["Beispiel Software GmbH", "Erfundene Straße 1, 12345 Musterstadt", "Rechnungsnummer: RE-2026-0815",
          "Rechnungsdatum: 03.04.2026", "1 Lizenz 119,00 €", "MwSt 19 %", "Gesamtbetrag 119,00 €"]


@pytest.fixture
def bestand(tmp_path):
    o = tmp_path / "bestand"
    o.mkdir()
    (o / "a.pdf").write_bytes(text_pdf(ZEILEN))
    (o / "kaputt.pdf").write_bytes(b"%PDF-1.4 kaputt")
    (o / "notiz.txt").write_text("Erfundene Notiz", encoding="utf-8")
    return o


@pytest.fixture
def gelesen(monkeypatch):
    """Zählt das echte Auslesen."""
    liste = []
    text, lies = erkennung.pdf_text, auslesen.lies
    monkeypatch.setattr(erkennung, "pdf_text", lambda d: liste.append("text") or text(d))
    monkeypatch.setattr(bestandsspeicher, "lies", lambda *a: liste.append("lies") or lies(*a))
    return liste


def _speicher(tmp_path, regeln=REGELN):
    return bestandsspeicher.Bestandsspeicher(tmp_path / "zustand.json", regeln)


def _beide(tmp_path, bestand, regeln=REGELN):
    s = _speicher(tmp_path, regeln)
    return zuordnung.lies_bestand(bestand, regeln, s.angaben), erkennung.lies_bestand(bestand, regeln, s.text)


def test_zweites_mal_liest_nichts_und_liefert_dasselbe(tmp_path, bestand, gelesen):
    voll = zuordnung.lies_bestand(bestand, REGELN), erkennung.lies_bestand(bestand, REGELN)
    assert _beide(tmp_path, bestand) == voll
    assert any(a.brutto for _, a in voll[0]) and voll[1].rechnungen
    gelesen.clear()
    assert _beide(tmp_path, bestand) == voll
    assert gelesen == []


def test_nur_die_neue_datei_wird_gelesen(tmp_path, bestand, gelesen):
    _beide(tmp_path, bestand)
    (bestand / "b.pdf").write_bytes(text_pdf([z.replace("119", "238") for z in ZEILEN]))
    gelesen.clear()
    erg = _beide(tmp_path, bestand)
    assert gelesen.count("lies") == 1
    assert erg == (zuordnung.lies_bestand(bestand, REGELN), erkennung.lies_bestand(bestand, REGELN))


@pytest.mark.parametrize("was", ["stand", "regeln"])
def test_andere_lesart_oder_regeln_lesen_neu(tmp_path, bestand, gelesen, monkeypatch, was):
    _beide(tmp_path, bestand)
    gelesen.clear()
    if was == "stand":
        monkeypatch.setattr(zuordnung, "ANGABEN", "belege auslesen neu")
    _beide(tmp_path, bestand, REGELN if was == "stand" else erkennung.Regeln(empfaenger=["Andere Firma"]))
    assert gelesen.count("lies") == 3


def test_nichts_lesbares_wird_nach_einem_tag_erneut_versucht(tmp_path, bestand, gelesen, monkeypatch):
    _beide(tmp_path, bestand)
    gelesen.clear()
    spaeter = bestandsspeicher.time.time() + bestandsspeicher.NICHTS_GILT + 1
    monkeypatch.setattr(bestandsspeicher.time, "time", lambda: spaeter)
    _beide(tmp_path, bestand)
    assert gelesen.count("lies") == 2  # die kaputte und die Notiz, nicht die lesbare Rechnung


@pytest.mark.parametrize("schaden", ["datei", "eintrag"])
def test_beschaedigter_zwischenstand_bricht_nichts_ab(tmp_path, bestand, schaden):
    voll = _beide(tmp_path, bestand)
    pfad = tmp_path / bestandsspeicher.DATEI
    assert pfad.stat().st_mode & 0o777 == 0o600
    if schaden == "datei":
        pfad.write_bytes(b"keine Datenbank" * 100)
    else:
        db = sqlite3.connect(pfad)
        db.execute("UPDATE gelesen SET inhalt = '{' WHERE schluessel LIKE 'angaben%'")
        db.commit()
        db.close()
    assert _beide(tmp_path, bestand) == voll


def test_zuordnen_liest_den_bestand_beim_zweiten_lauf_nicht_mehr(tmp_path, bestand, gelesen, capsys):
    (tmp_path / "config.toml").write_text('[archiv]\ntyp = "lokal"\npfad = "archiv"\n[index]\npfad = "manifest.jsonl"\nzustand = '
                                          '"zustand.json"\n[erkennung]\nbestand = "bestand"\n', encoding="utf-8")
    cfg = ["--config", str(tmp_path / "config.toml"), "zuordnen"]
    assert main(cfg) == 0
    erster = capsys.readouterr().out
    gelesen.clear()
    assert main(cfg) == 0
    assert gelesen == [] and capsys.readouterr().out == erster


def test_recherche_nimmt_die_gemerkten_angaben(tmp_path, bestand, gelesen):
    from types import SimpleNamespace

    k = SimpleNamespace(bestand=bestand, regeln=REGELN, zustand_pfad=tmp_path / "zustand.json", index_pfad=tmp_path / "manifest.jsonl")
    erst = [(d.sha256, d.angaben) for d in recherche.datev_bestand(k)]
    gelesen.clear()
    assert [(d.sha256, d.angaben) for d in recherche.datev_bestand(k)] == erst and erst
    assert gelesen == []
