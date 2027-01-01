import hashlib
import json
import re
import sqlite3

import pytest

from belege import bewegungen, manifest
from belege.cli import main


def test_ablauf(tmp_path, capsys, zugferd_pdf, basicwl_pdf, scan_jpg):
    (tmp_path / "config.toml").write_text(
        '[archiv]\ntyp = "lokal"\npfad = "archiv"\n[index]\npfad = "manifest.jsonl"\nzustand = "zustand.json"\n',
        encoding="utf-8",
    )
    eingang = tmp_path / "eingang"
    eingang.mkdir()
    (eingang / "re.pdf").write_bytes(zugferd_pdf)
    (eingang / "scan.jpg").write_bytes(scan_jpg)
    (eingang / "notiz.txt").write_text("x")
    cfg = ["--config", str(tmp_path / "config.toml")]

    assert main(cfg + ["ordner", str(eingang)]) == 0
    out = capsys.readouterr().out
    assert "2 neu archiviert" in out and "übersprungen" in out

    assert main(cfg + ["ordner", str(eingang)]) == 0
    assert "0 neu archiviert, 2 schon vorhanden" in capsys.readouterr().out

    assert main(cfg + ["pruefen"]) == 0
    assert "2 Dokumente geprüft, 0 Fehler" in capsys.readouterr().out

    assert main(cfg + ["liste"]) == 0
    assert "1× zugferd" in capsys.readouterr().out

    (tmp_path / "wl.pdf").write_bytes(basicwl_pdf)
    assert main(["format", str(tmp_path / "wl.pdf")]) == 1
    assert "keine E-Rechnung" in capsys.readouterr().out


def test_auslesen_ohne_config(tmp_path, capsys, monkeypatch, ubl_xml):
    """AC-10: je Datei ein JSON-Objekt mit Dateiname, Angaben und fehlenden Pflichtangaben; ohne config.toml."""
    from conftest import text_pdf

    monkeypatch.chdir(tmp_path)
    (tmp_path / "a.pdf").write_bytes(text_pdf(["Beispiel Laden UG", "99999 Irgendwo", "Datum: 02.03.2026",
                                               "1 Kaffee 3,50 €", "MwSt 7 % 0,23 €", "Gesamt 3,50 €"]))
    (tmp_path / "b.xml").write_bytes(ubl_xml)
    assert main(["auslesen", "a.pdf", "b.xml"]) == 0
    zeilen = [json.loads(z) for z in capsys.readouterr().out.splitlines() if z.strip()]
    assert [z["datei"] for z in zeilen] == ["a.pdf", "b.xml"]
    assert zeilen[0]["angaben"]["quelle"] == "text" and zeilen[0]["angaben"]["brutto"] == "3.50"
    assert zeilen[0]["kleinbetrag"] and zeilen[0]["fehlt"] == []
    assert zeilen[1]["angaben"]["quelle"] == "xml" and zeilen[1]["angaben"]["brutto"] == "23.80"
    assert zeilen[1]["pruefbar"] and "Rechnungsnummer" not in zeilen[1]["fehlt"] and zeilen[1]["fehlt"]

    assert main(["auslesen", "a.pdf", "fehlt.pdf"]) == 1
    aus = capsys.readouterr()
    assert "fehlt.pdf" in aus.err and len([z for z in aus.out.splitlines() if z.strip()]) == 1


def test_vorschlagen_ohne_config(tmp_path, capsys, monkeypatch, ubl_xml):
    """#21 AC-8: je Datei ein JSON-Objekt mit Dateiname und Vorschlag; ohne config.toml."""
    from conftest import text_pdf

    monkeypatch.chdir(tmp_path)
    kopf = ("Konto;Beschriftung Konto;Datum;BU;Gegenkonto;Beschriftung Gegenkonto;Buchungstext;Belegfeld 1;"
            "Umsatz Soll;Umsatz Haben")
    zeilen = [kopf, "70001;Beispiel Laden UG;02.01.2026;402;6640;Bewirtung;Laden;ERF-1;;3,50",
              "70001;Beispiel Laden UG;02.02.2026;402;6640;Bewirtung;Laden;ERF-2;;3,50",
              "70002;Hosting Anbieter;03.02.2026;401;6495;Wartung;Hosting;ERF-3;;23,80"]
    (tmp_path / "kb.csv").write_bytes(("\n".join(zeilen) + "\n").encode("utf-8-sig"))
    (tmp_path / "a.pdf").write_bytes(text_pdf(["Beispiel Laden UG", "99999 Irgendwo", "Datum: 02.03.2026",
                                               "1 Kaffee 3,50 €", "MwSt 7 % 0,23 €", "Gesamt 3,50 €"]))
    (tmp_path / "b.xml").write_bytes(ubl_xml)
    assert main(["vorschlagen", "--kontoblatt", "kb.csv", "a.pdf", "b.xml"]) == 0
    zeilen = [json.loads(z) for z in capsys.readouterr().out.splitlines() if z.strip()]
    assert [z["datei"] for z in zeilen] == ["a.pdf", "b.xml"]
    assert zeilen[0]["vorschlag"] == {"konto": 70001, "gegenkonto": 6640, "schluessel": "402", "sicher": True}
    assert zeilen[1]["vorschlag"]["konto"] == 70002

    assert main(["vorschlagen", "--kontoblatt", "kb.csv", "a.pdf", "fehlt.pdf"]) == 1
    aus = capsys.readouterr()
    assert "fehlt.pdf" in aus.err and len([z for z in aus.out.splitlines() if z.strip()]) == 1
    assert main(["vorschlagen", "--kontoblatt", "fehlt.csv", "a.pdf"]) == 1
    assert "fehlt.csv" in capsys.readouterr().err


# ---- #19: belege zuordnen (AC-7 bis AC-9) ------------------------------------------------------------------------

CONFIG = '[archiv]\ntyp = "lokal"\npfad = "archiv"\n[index]\npfad = "manifest.jsonl"\nzustand = "zustand.json"\n'
AUSGABE = re.compile(r"\d+ Zahlungen geprüft, \d+ neu zugeordnet, \d+ insgesamt zugeordnet, \d+ offen\n")


def _bewegung(fid: str, betrag: float, richtung: str, status: str, name: str) -> dict:
    return {"id": fid, "amount": betrag, "direction": richtung, "status": status, "currency": "EUR",
            "executed": "2026-04-10T09:00:00Z", "participantName": name, "description": "Erfundene Zahlung"}


def _zuordnen_bestand(tmp_path) -> list[str]:
    from conftest import text_pdf

    (tmp_path / "config.toml").write_text(CONFIG, encoding="utf-8")
    eingang = tmp_path / "eingang"
    eingang.mkdir()
    (eingang / "a.pdf").write_bytes(text_pdf(["Beispiel Software GmbH", "Erfundene Straße 1, 12345 Musterstadt",
                                              "Rechnungsdatum: 03.04.2026", "1 Lizenz 119,00 €", "MwSt 19 %",
                                              "Gesamtbetrag 119,00 €"]))
    (eingang / "b.pdf").write_bytes(text_pdf(["Muster Druck GmbH", "Erfundene Straße 2, 12345 Musterstadt",
                                              "Rechnungsdatum: 05.04.2026", "1 Druck 42,00 €", "MwSt 19 %",
                                              "Gesamtbetrag 42,00 €"]))
    cfg = ["--config", str(tmp_path / "config.toml")]
    assert main(cfg + ["ordner", str(eingang)]) == 0
    bewegungen.Speicher(tmp_path / "bewegungen.sqlite").speichere([
        _bewegung("T1", 119.0, "Outgoing", "Completed", "Beispiel Software GmbH"),
        _bewegung("T2", 42.0, "Outgoing", "ToPay", "Muster Druck GmbH"),
        _bewegung("T3", 10.0, "Incoming", "Completed", "Niemand Bekanntes")], "2026-04-11T05:17:00+00:00")
    return cfg


def _stand(tmp_path) -> dict:
    dateien = [p for p in (tmp_path / "archiv").rglob("*") if p.is_file()] + [tmp_path / "manifest.jsonl"]
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in dateien}


def _paare(tmp_path) -> list:
    db = sqlite3.connect(tmp_path / "bewegungen.sqlite")
    try:
        return db.execute("SELECT finom_id, betrag, regel FROM zuordnung").fetchall()
    finally:
        db.close()


def test_19_ac7_zuordnen_zweimal(tmp_path, capsys):
    cfg = _zuordnen_bestand(tmp_path)
    capsys.readouterr()
    vorher = _stand(tmp_path)
    assert main(cfg + ["zuordnen"]) == 0
    aus = capsys.readouterr().out
    assert AUSGABE.fullmatch(aus) and "1 neu zugeordnet" in aus and "1 insgesamt zugeordnet" in aus
    assert _paare(tmp_path) == [("T1", 11900, "name")]
    assert main(cfg + ["zuordnen"]) == 0
    aus = capsys.readouterr().out
    assert AUSGABE.fullmatch(aus) and "0 neu zugeordnet" in aus and "1 insgesamt zugeordnet" in aus
    assert _paare(tmp_path) == [("T1", 11900, "name")]
    assert _stand(tmp_path) == vorher


@pytest.mark.parametrize("grund", ["falsche_zahlung", "kein_beleg"])
def test_375_lauf_bildet_ein_geloestes_paar_nicht_wieder(tmp_path, capsys, grund):
    """Echter Weg: einlesen, `zuordnen`, „Stimmt nicht“, `zuordnen` erneut; Archiv und Manifest bleiben unverändert."""
    from belege import zuordnung

    cfg = _zuordnen_bestand(tmp_path)
    vorher = _stand(tmp_path)
    assert main(cfg + ["zuordnen"]) == 0
    s = zuordnung.Speicher(tmp_path / "bewegungen.sqlite")
    [(_, sha)] = s.lese()[1]
    assert s.stimmt_nicht(sha, grund, "2026-04-12T08:00:00+00:00") == ["T1"]
    capsys.readouterr()
    assert main(cfg + ["zuordnen"]) == 0
    aus = capsys.readouterr().out
    assert AUSGABE.fullmatch(aus) and "0 neu zugeordnet, 0 insgesamt zugeordnet" in aus
    assert s.lese()[1] == [] and _paare(tmp_path) == [("T1", 11900, "name")]  # die alte Zeile steht unverändert da
    assert s.stimmt_nicht_zurueck(sha, "2026-04-13T08:00:00+00:00") == ["T1"]
    assert main(cfg + ["zuordnen"]) == 0
    assert "0 neu zugeordnet, 1 insgesamt zugeordnet" in capsys.readouterr().out
    assert _stand(tmp_path) == vorher


@pytest.mark.parametrize("grund", ["falsche_zahlung", "kein_beleg"])
def test_375_geloester_beleg_deckt_die_zahlung_nicht_ueber_den_bestand(tmp_path, capsys, grund):
    """Dieselbe Datei liegt auch im DATEV-Bestand: Das gelöste Paar kommt nicht als Deckung zurück."""
    from belege import zuordnung

    cfg = _zuordnen_bestand(tmp_path)
    (tmp_path / "config.toml").write_text(CONFIG + '[erkennung]\nbestand = "eingang"\n', encoding="utf-8")
    assert main(cfg + ["zuordnen"]) == 0
    s = zuordnung.Speicher(tmp_path / "bewegungen.sqlite")
    [(_, sha)] = s.lese()[1]
    s.stimmt_nicht(sha, grund, "2026-04-12T08:00:00+00:00")
    capsys.readouterr()
    assert main(cfg + ["zuordnen"]) == 0
    assert "0 bei DATEV gedeckt (0 neu)" in capsys.readouterr().out
    assert (s.gedeckte(), s.lese()[1]) == ([], [])


@pytest.mark.parametrize("doppel", ["archiv", "bestand"])
def test_375_sperre_gilt_fuer_das_doppel_auch_wenn_die_datei_danach_kein_beleg_ist(tmp_path, capsys, doppel):
    """Gegenprüfung: „Falsche Zahlung“, dann „Kein Beleg“ zum selben Exemplar; das zweite Exemplar bekommt die Zahlung nicht."""
    from belege import zuordnung
    from conftest import text_pdf

    zeilen = ["Beispiel Software GmbH", "Erfundene Straße 1, 12345 Musterstadt", "Rechnungsnummer: RE-2026-1",
              "Rechnungsdatum: 03.04.2026", "1 Lizenz 119,00 €", "MwSt 19 %", "Gesamtbetrag 119,00 €"]
    (tmp_path / "config.toml").write_text(CONFIG + '[erkennung]\nbestand = "bestand"\n', encoding="utf-8")
    cfg = ["--config", str(tmp_path / "config.toml")]
    for ordner in ("eingang", "bestand"):
        (tmp_path / ordner).mkdir()
    (tmp_path / "eingang" / "a.pdf").write_bytes(text_pdf(zeilen))
    assert main(cfg + ["ordner", str(tmp_path / "eingang")]) == 0
    bewegungen.Speicher(tmp_path / "bewegungen.sqlite").speichere(
        [_bewegung("T1", 119.0, "Outgoing", "Completed", "Beispiel Software GmbH")], "2026-04-11T05:17:00+00:00")
    assert main(cfg + ["zuordnen"]) == 0
    s = zuordnung.Speicher(tmp_path / "bewegungen.sqlite")
    [(_, sha)] = s.lese()[1]
    assert s.stimmt_nicht(sha, "falsche_zahlung", "2026-04-12T08:00:00+00:00") == ["T1"]
    ziel = tmp_path / ("eingang" if doppel == "archiv" else "bestand")
    (ziel / "a2.pdf").write_bytes(text_pdf([*zeilen, "Zweitschrift"]))
    if doppel == "archiv":
        assert main(cfg + ["ordner", str(ziel)]) == 0
    for _ in range(2):  # zuerst nur gesperrt, dann zusätzlich markiert
        capsys.readouterr()
        assert main(cfg + ["zuordnen"]) == 0
        aus = capsys.readouterr().out
        assert "0 neu zugeordnet" in aus and "0 bei DATEV gedeckt (0 neu)" in aus
        s.stimmt_nicht(sha, "kein_beleg", "2026-04-12T08:01:00+00:00")
    assert (s.lese()[1], s.gedeckte()) == ([], [])


def test_383_ac4_lauf_ordnet_die_spaetere_rechnung_zu_und_ersetzt_den_eigenbeleg(tmp_path, capsys):
    """Echter Weg: T1 trägt nur einen Eigenbeleg, die Rechnung a.pdf liegt im Archiv; `zuordnen` hängt sie an T1."""
    from belege import zuordnung

    cfg = _zuordnen_bestand(tmp_path)
    s = zuordnung.Speicher(tmp_path / "bewegungen.sqlite")
    assert s.nachreichen("T1", "E-EIGEN", 11900, "2026-04-11T08:00:00+00:00", regel="eigenbeleg")
    vorher = _stand(tmp_path)
    capsys.readouterr()
    assert main(cfg + ["zuordnen"]) == 0
    aus = capsys.readouterr().out
    assert AUSGABE.fullmatch(aus) and "1 neu zugeordnet" in aus
    [(fid, sha)] = s.lese()[1]
    assert fid == "T1" and sha != "E-EIGEN"
    assert zuordnung.lies_ersetzt(s.pfad) == {"E-EIGEN": {"zeit": zuordnung.lies_ersetzt(s.pfad)["E-EIGEN"]["zeit"], "durch": sha}}
    assert sorted(_paare(tmp_path)) == [("T1", 11900, "eigenbeleg"), ("T1", 11900, "name")]  # beide Zeilen stehen da
    assert _stand(tmp_path) == vorher
    capsys.readouterr()
    assert main(cfg + ["zuordnen"]) == 0
    assert "0 neu zugeordnet, 1 insgesamt zugeordnet" in capsys.readouterr().out


def test_383_ac4_datev_bestand_deckt_eine_zahlung_mit_eigenbeleg_nicht(tmp_path, capsys):
    """Die Rechnung liegt nur im DATEV-Bestand: T1 bleibt beim Eigenbeleg, keine Deckung."""
    from belege import zuordnung
    from conftest import text_pdf

    (tmp_path / "config.toml").write_text(CONFIG + '[erkennung]\nbestand = "bestand"\n', encoding="utf-8")
    cfg = ["--config", str(tmp_path / "config.toml")]
    (tmp_path / "bestand").mkdir()
    (tmp_path / "bestand" / "a.pdf").write_bytes(text_pdf(["Beispiel Software GmbH", "Erfundene Straße 1, 12345 Musterstadt",
                                                           "Rechnungsdatum: 03.04.2026", "1 Lizenz 119,00 €", "MwSt 19 %",
                                                           "Gesamtbetrag 119,00 €"]))
    bewegungen.Speicher(tmp_path / "bewegungen.sqlite").speichere(
        [_bewegung("T1", 119.0, "Outgoing", "Completed", "Beispiel Software GmbH")], "2026-04-11T05:17:00+00:00")
    s = zuordnung.Speicher(tmp_path / "bewegungen.sqlite")
    assert s.nachreichen("T1", "E-EIGEN", 11900, "2026-04-11T08:00:00+00:00", regel="eigenbeleg")
    capsys.readouterr()
    assert main(cfg + ["zuordnen"]) == 0
    assert "0 bei DATEV gedeckt (0 neu)" in capsys.readouterr().out
    assert (s.gedeckte(), s.lese()[1], zuordnung.lies_ersetzt(s.pfad)) == ([], [("T1", "E-EIGEN")], {})


def test_19_ac8_ohne_tabelle_transaktion(tmp_path, capsys):
    (tmp_path / "config.toml").write_text(CONFIG, encoding="utf-8")
    assert main(["--config", str(tmp_path / "config.toml"), "zuordnen"]) == 0
    assert capsys.readouterr().out.startswith("0 Zahlungen geprüft, 0 neu zugeordnet")


def _fehlender_eintrag(tmp_path) -> str:
    sha = "f" * 64
    manifest.anhaengen(tmp_path / "manifest.jsonl", manifest.Eintrag(
        sha256=sha, groesse=1, mime="application/pdf", format="pdf", dateiname="fehlt.pdf", quelle="datei",
        quell_id=None, empfangen_am=None, aufgenommen_am="2026-04-11T05:17:00+00:00"))
    return sha


def test_19_ac8_archiv_liefert_nicht_nichts_gespeichert(tmp_path, capsys):
    cfg = _zuordnen_bestand(tmp_path)
    _fehlender_eintrag(tmp_path)
    assert main(cfg + ["zuordnen"]) == 1
    assert _paare(tmp_path) == []
    assert "fehlt.pdf" not in capsys.readouterr().out


def test_19_ac9_zwischenstand_spart_archiv(tmp_path):
    from belege import zuordnung
    from belege.auslesen import Angaben

    cfg = _zuordnen_bestand(tmp_path)
    sha = _fehlender_eintrag(tmp_path)
    zuordnung.Speicher(tmp_path / "bewegungen.sqlite").speichere({sha: Angaben()}, [], "2026-04-11T05:17:00+00:00")
    assert main(cfg + ["zuordnen"]) == 0  # nicht aus dem Archiv gelesen
    db = sqlite3.connect(tmp_path / "bewegungen.sqlite")
    db.execute("UPDATE beleg_angaben SET programm = 'belege 0.0.0' WHERE sha256 = ?", (sha,))
    db.commit()
    db.close()
    assert main(cfg + ["zuordnen"]) == 1  # andere Version: neu lesen, das Archiv liefert es nicht


# ---- #96: belege kontieren (AC-5) --------------------------------------------------------------------------------

KONTIEREN = re.compile(r"\d+ Belege, \d+ sicher, \d+ wahrscheinlich, \d+ unsicher, \d+ entschieden\n")
KONTOBLATT_96 = [
    "70001;Beispiel Software GmbH;05.01.2026;401;6300;Software;Beispiel;ERF-1;;119,00",
    "70001;Beispiel Software GmbH;05.02.2026;401;6300;Software;Beispiel;ERF-2;;119,00",
    "70001;Beispiel Software GmbH;05.03.2026;401;6300;Software;Beispiel;ERF-3;;119,00",
]


def _kontieren_bestand(tmp_path, ubl_xml, kontierung: str = '[kontierung]\nkontoblatt = "kontoblatt.csv"\n') -> list[str]:
    from conftest import text_pdf

    (tmp_path / "config.toml").write_text(CONFIG + '[zuordnung]\nab = "2026-04-01"\n' + kontierung, encoding="utf-8")
    kopf = ("Konto;Beschriftung Konto;Datum;BU;Gegenkonto;Beschriftung Gegenkonto;Buchungstext;Belegfeld 1;"
            "Umsatz Soll;Umsatz Haben")
    (tmp_path / "kontoblatt.csv").write_bytes(("\n".join([kopf, *KONTOBLATT_96]) + "\n").encode("utf-8-sig"))
    eingang = tmp_path / "eingang"
    eingang.mkdir()
    for name, tag in (("vorher.pdf", "03.03.2026"), ("nachher.pdf", "03.04.2026")):
        (eingang / name).write_bytes(text_pdf(["Beispiel Software GmbH", "Erfundene Straße 1, 12345 Musterstadt",
                                               f"Rechnungsdatum: {tag}", "1 Lizenz 119,00 €", "MwSt 19 %",
                                               "Gesamtbetrag 119,00 €"]))
    (eingang / "e-rechnung.xml").write_bytes(ubl_xml)  # Rechnungsdatum 2027-01-07, Aussteller unbekannt
    cfg = ["--config", str(tmp_path / "config.toml")]
    assert main(cfg + ["ordner", str(eingang)]) == 0
    return cfg


def _vorschlaege(tmp_path) -> list[tuple]:
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    try:
        return db.execute("SELECT dateiname, stufe, gruende, betrag, datum, format FROM vorschlag ORDER BY datum").fetchall()
    finally:
        db.close()


def test_96_ac5_kontieren_zwei_vorschlaege_nur_zahlen(tmp_path, capsys, ubl_xml):
    import os
    import stat

    cfg = _kontieren_bestand(tmp_path, ubl_xml)
    capsys.readouterr()
    vorher = _stand(tmp_path)
    assert main(cfg + ["kontieren"]) == 0
    aus = capsys.readouterr()
    assert KONTIEREN.fullmatch(aus.out), aus.out
    assert aus.out == "2 Belege, 0 sicher, 1 wahrscheinlich, 1 unsicher, 0 entschieden\n"
    for geheim in ("Beispiel", "Hosting", ".pdf", ".xml", "70001", "6300", "119"):
        assert geheim not in aus.out + aus.err
    zeilen = _vorschlaege(tmp_path)
    assert [(z[0], z[1], z[3], z[4]) for z in zeilen] == [("nachher.pdf", "wahrscheinlich", 11900, "2026-04-03"),
                                                          ("e-rechnung.xml", "unsicher", 2380, "2027-01-07")]
    formate = {e.dateiname: e.format for e in manifest.lese_index(tmp_path / "manifest.jsonl")}
    assert [z[5] for z in zeilen] == [formate["nachher.pdf"], formate["e-rechnung.xml"]] == ["pdf", "e-rechnung-xml"]
    assert json.loads(zeilen[0][2]) == [] and json.loads(zeilen[1][2]) == ["Lieferant unbekannt"]
    assert stat.S_IMODE(os.stat(tmp_path / "buchungen.sqlite").st_mode) == 0o600
    assert _stand(tmp_path) == vorher  # Archiv und Index unverändert


def test_96_ac5_ohne_kontierung_geschieht_nichts(tmp_path, capsys, ubl_xml):
    cfg = _kontieren_bestand(tmp_path, ubl_xml, kontierung="")
    capsys.readouterr()
    assert main(cfg + ["kontieren"]) == 0
    aus = capsys.readouterr()
    assert "Kontierung nicht eingerichtet" in aus.out + aus.err
    assert not (tmp_path / "buchungen.sqlite").exists()


def test_96_ac5_kontoblatt_fehlt_ausgang_1(tmp_path, capsys, ubl_xml):
    cfg = _kontieren_bestand(tmp_path, ubl_xml)
    (tmp_path / "kontoblatt.csv").unlink()
    capsys.readouterr()
    assert main(cfg + ["kontieren"]) == 1
    assert capsys.readouterr().err.strip()
    assert not (tmp_path / "buchungen.sqlite").exists() or _vorschlaege(tmp_path) == []


def test_96_kontieren_archiv_liefert_nicht_nichts_gespeichert(tmp_path, capsys, ubl_xml):
    cfg = _kontieren_bestand(tmp_path, ubl_xml)
    manifest.anhaengen(tmp_path / "manifest.jsonl", manifest.Eintrag(
        sha256="f" * 64, groesse=1, mime="application/pdf", format="pdf", dateiname="fehlt.pdf", quelle="datei",
        quell_id=None, empfangen_am="2026-04-05T08:00:00+00:00", aufgenommen_am="2026-04-11T05:17:00+00:00"))
    capsys.readouterr()
    assert main(cfg + ["kontieren"]) == 1
    aus = capsys.readouterr()
    assert "fehlt.pdf" not in aus.out + aus.err
    assert not (tmp_path / "buchungen.sqlite").exists() or _vorschlaege(tmp_path) == []



# --- #23 belege datev-uebergabe --quartal --ausgabe (Spec docs/specs/datev/quartalspaket.md) ---------------------------

import csv  # noqa: E402
import io  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402

from belege.archiv import LokalesArchiv, dokument_schluessel  # noqa: E402
from belege.eingang.kern import nimm_auf  # noqa: E402

UEBERGABE_CONFIG = ('[archiv]\ntyp = "lokal"\npfad = "archiv"\n[index]\npfad = "manifest.jsonl"\nzustand = "zustand.json"\n'
                    '[datev]\nbankkonto = 1840\n')
NAMEN_Q = [(70001, "Beispielfirma GmbH", "lieferant"), (70002, "Musterstrom AG", "lieferant"),
           (10011, "Musterkunde AG", "lieferant"), (6805, "Telefon", "gegenkonto"), (6815, "Hosting", "gegenkonto"),
           (4400, "Erlöse 19 %", "gegenkonto")]


def _quartal_bestand(tmp_path, faelle=None, config=UEBERGABE_CONFIG):
    """Erfundene Daten: zwei Eingangs-, eine Ausgangsrechnung im Quartal 4/2026 und ein offener (unsicherer) Beleg."""
    from conftest import belegarten, buchungsdaten

    (tmp_path / "config.toml").write_text(config, encoding="utf-8")
    archiv = LokalesArchiv(tmp_path / "archiv")
    faelle = faelle or [(70001, 6805, "401", 11900, "2026-10-01", "sicher"),
                        (70002, 6805, "401", 2380, "2026-11-15", "wahrscheinlich"),
                        (10011, 4400, "", 10700, "2026-12-31", "sicher"),
                        (70001, 6815, "401", 4200, "2026-12-10", "unsicher")]
    vorschlaege = []
    for i, (konto, gegen, schl, betrag, datum, stufe) in enumerate(faelle):
        daten = f"%PDF-1.4\n% erfunden: Beleg {i} {konto} {betrag}\n%%EOF\n".encode()
        sha = nimm_auf(archiv, daten, dateiname=f"beleg{i}.pdf", quelle="datei").eintrag.sha256
        vorschlaege.append(dict(sha256=sha, konto=konto, gegenkonto=gegen, schluessel=schl, betrag=betrag, datum=datum,
                                stufe=stufe, rechnungsnummer=f"ERF-{i}", dateiname=f"beleg{i}.pdf"))
    buchungsdaten(tmp_path / "buchungen.sqlite", vorschlaege, (), NAMEN_Q)
    belegarten(tmp_path / "bewegungen.sqlite", {v["sha256"]: "rechnung" for v in vorschlaege})
    return ["--config", str(tmp_path / "config.toml")], [v["sha256"] for v in vorschlaege]


def _uebergabe(cfg, ausgabe, quartal="2026-4"):
    return main(cfg + ["datev-uebergabe", "--quartal", quartal, "--ausgabe", str(ausgabe)])


def _csv(pfad: Path) -> list[list[str]]:
    return list(csv.reader(io.StringIO(pfad.read_bytes().decode("cp1252")), delimiter=";"))


def _quartal_stand(tmp_path) -> dict[str, str]:
    """Prüfsummen von Archiv und Datenbanken (ohne WAL-Hilfsdateien)."""
    pfade = [p for p in (tmp_path / "archiv").rglob("*") if p.is_file()]
    pfade += [tmp_path / "buchungen.sqlite", tmp_path / "bewegungen.sqlite"]
    return {p.relative_to(tmp_path).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in pfade}


def test_uebergabe_ende_zu_ende(tmp_path, capsys):
    """Ende zu Ende, AC-5, AC-10, AC-11: drei Buchungen, zwei ZIPs, Anleitung, Prüfsummen; ein offener Beleg gemeldet;
    keine Zahlungsbuchung; Archiv und Datenbank unverändert."""
    cfg, shas = _quartal_bestand(tmp_path)
    vorher = _quartal_stand(tmp_path)
    aus = tmp_path / "paket-2026-4"
    assert _uebergabe(cfg, aus) == 0
    out = capsys.readouterr().out

    namen = sorted(p.relative_to(aus).as_posix() for p in aus.rglob("*") if p.is_file())
    for name in ("EXTF_Buchungsstapel_20261001_20261231.csv", "Belege_Eingang_20261001_20261231.zip",
                 "Belege_Ausgang_20261001_20261231.zip", "ANLEITUNG_Steuerberater.txt", "Pruefsummen.txt"):
        assert name in namen
    kopf, _, *stapel = _csv(aus / "EXTF_Buchungsstapel_20261001_20261231.csv")
    assert kopf[14:16] == ["20261001", "20261231"]
    assert sorted((z[0], z[1], z[6], z[7], z[8]) for z in stapel) == sorted([
        ("119,00", "S", "6805", "70001", "401"), ("23,80", "S", "6805", "70002", "401"),
        ("107,00", "S", "10011", "4400", "")])
    assert all("1840" not in (z[6], z[7]) for z in stapel), "keine Zahlungsbuchung (AC-10)"
    anleitung = (aus / "ANLEITUNG_Steuerberater.txt").read_text(encoding="utf-8")
    assert re.search(r"Zahlungen[^.]*Bankabruf", anleitung, re.S)

    offen = [z for z in out.splitlines() if "offen" in z.lower()]
    assert offen and any(re.search(r"\b1\b", z) for z in offen), out
    assert "unsicher" in out
    assert _quartal_stand(tmp_path) == vorher, "Archiv und Datenbank nur lesen (AC-11)"


@pytest.mark.parametrize("quartal", ["2026-5", "2026", "abc"])
def test_uebergabe_ungueltiges_quartal(tmp_path, capsys, quartal):
    """AC-6: Ausgang 1, Meldung nennt das Format, kein Ordner."""
    cfg, _ = _quartal_bestand(tmp_path)
    assert _uebergabe(cfg, tmp_path / "aus", quartal) == 1
    fehler = capsys.readouterr()
    assert "2026-4" in fehler.err + fehler.out
    assert not (tmp_path / "aus").exists()


def test_uebergabe_vorhandener_ordner_bleibt_unveraendert(tmp_path, capsys):
    """AC-7: vorhandener Ausgabeordner → Ausgang 1, keine Datei darin verändert, nichts dazugekommen."""
    cfg, _ = _quartal_bestand(tmp_path)
    aus = tmp_path / "aus"
    aus.mkdir()
    (aus / "Pruefsummen.txt").write_text("alt", encoding="utf-8")
    assert _uebergabe(cfg, aus) == 1
    assert [p.name for p in aus.iterdir()] == ["Pruefsummen.txt"]
    assert (aus / "Pruefsummen.txt").read_text(encoding="utf-8") == "alt"


@pytest.mark.parametrize("schaden", ["beschaedigt", "fehlt"])
def test_uebergabe_archivfehler_kein_ordner(tmp_path, capsys, schaden):
    """AC-8: Archivinhalt passt nicht zum SHA-256 oder fehlt → Ausgang 1 mit Meldung, kein Ausgabeordner."""
    cfg, shas = _quartal_bestand(tmp_path)
    datei = tmp_path / "archiv" / dokument_schluessel(shas[0])
    datei.parent.chmod(0o700)
    datei.chmod(0o600)
    if schaden == "beschaedigt":
        datei.write_bytes(b"%PDF-1.4 veraendert")
    else:
        datei.unlink()
    assert _uebergabe(cfg, tmp_path / "aus") == 1
    fehler = capsys.readouterr()
    assert re.search(r"beschädigt|nicht im Archiv|fehlt", fehler.err + fehler.out)
    assert not (tmp_path / "aus").exists()


def test_uebergabe_platzhalter_in_anleitung_und_warnung(tmp_path, capsys):
    """AC-9: ohne Berater- und Mandantennummer: „PLATZHALTER“ bei beiden in der Anleitung, Warnung auf der Konsole."""
    cfg, _ = _quartal_bestand(tmp_path)
    aus = tmp_path / "aus"
    assert _uebergabe(cfg, aus) == 0
    out = capsys.readouterr().out
    anleitung = (aus / "ANLEITUNG_Steuerberater.txt").read_text(encoding="utf-8").splitlines()
    for nummer in ("Beraternummer", "Mandantennummer"):
        assert any(nummer in z and "PLATZHALTER" in z for z in anleitung), nummer
        assert nummer in out
    assert "platzhalter" in out.lower()
    assert not any("Bankkonto" in z and "PLATZHALTER" in z for z in anleitung), "Bankkonto wird hier nicht gebraucht"


@pytest.mark.parametrize("faelle", [
    [(70001, 6805, "401", 11900, "2026-09-30", "sicher")],
    [(70001, 6805, "401", 11900, "2026-11-04", "unsicher")],
], ids=["nur-vorquartal", "nur-offen"])
def test_uebergabe_leeres_quartal(tmp_path, capsys, faelle):
    """AC-12: nichts Gebuchtes im Quartal → Ausgang 1, Meldung, kein Ordner."""
    cfg, _ = _quartal_bestand(tmp_path, faelle)
    assert _uebergabe(cfg, tmp_path / "aus") == 1
    fehler = capsys.readouterr()
    assert "nichts gebucht" in (fehler.err + fehler.out).lower()
    assert not (tmp_path / "aus").exists()


def test_uebergabe_aendert_rechte_und_inhalt_der_datenbank_nicht(tmp_path, capsys):
    """Adversary F002 (AC-11): buchungen.sqlite mit Modus 0644 bleibt nach dem Lauf in Modus und Bytes gleich."""
    cfg, _ = _quartal_bestand(tmp_path)
    db = tmp_path / "buchungen.sqlite"
    db.chmod(0o644)
    vorher = (db.stat().st_mode, db.read_bytes())
    assert _uebergabe(cfg, tmp_path / "aus") == 0
    assert (db.stat().st_mode, db.read_bytes()) == vorher


def test_uebergabe_ohne_datenbank_ausgang_1(tmp_path, capsys):
    """Fehlt buchungen.sqlite, endet der Befehl mit Ausgang 1 und klarer Meldung, ohne die Datei anzulegen."""
    cfg, _ = _quartal_bestand(tmp_path)
    (tmp_path / "buchungen.sqlite").unlink()
    assert _uebergabe(cfg, tmp_path / "aus") == 1
    assert "buchungen.sqlite fehlt" in capsys.readouterr().err
    assert not (tmp_path / "buchungen.sqlite").exists() and not (tmp_path / "aus").exists()


# ==== #108: Probe mit --ausgabe neben echten Übergaben =============================================================

def _probe_anleitung(ordner: Path) -> str:
    return (ordner / "ANLEITUNG_Steuerberater.txt").read_text(encoding="utf-8")


def test_108_ac8_probe_nach_erster_uebergabe_nur_neues_nichts_festgehalten(tmp_path, capsys):
    """AC-8: nach einer echten Übergabe enthält die Probe nur Neues, trägt PROBE oben und hält nichts fest."""
    from belege import buchungen

    cfg, shas = _quartal_bestand(tmp_path)
    assert main(cfg + ["datev-uebergabe", "--quartal", "2026-4"]) == 0
    db = tmp_path / "uebergaben.sqlite"
    vorher = (db.stat().st_mode, db.read_bytes())
    buchungen.Speicher(tmp_path / "buchungen.sqlite").entscheide(shas[3], 70001, 6815, "401",
                                                                 "2027-01-10T08:00:00+00:00")
    capsys.readouterr()

    aus = tmp_path / "probe"
    assert _uebergabe(cfg, aus) == 0
    assert "Probe, nicht festgehalten" in capsys.readouterr().out
    _, _, *stapel = _csv(aus / "EXTF_Buchungsstapel_20261001_20261231.csv")
    assert [(z[0], z[6], z[7]) for z in stapel] == [("42,00", "6815", "70001")]
    assert _probe_anleitung(aus).startswith("PROBE – nicht an das Steuerbüro geben")
    assert (db.stat().st_mode, db.read_bytes()) == vorher
    assert [p.name for p in (tmp_path / "uebergaben").iterdir()] == ["2026-Q4_1"]


def test_108_ac8_probe_ohne_fruehere_uebergabe_legt_keinen_speicher_an(tmp_path, capsys):
    """AC-8: ohne frühere Übergabe ist die Probe alles Gebuchte; uebergaben.sqlite und daten/uebergaben/ entstehen nicht."""
    cfg, _ = _quartal_bestand(tmp_path)
    aus = tmp_path / "probe"
    assert _uebergabe(cfg, aus) == 0
    assert "Probe, nicht festgehalten" in capsys.readouterr().out
    assert len(_csv(aus / "EXTF_Buchungsstapel_20261001_20261231.csv")[2:]) == 3
    assert _probe_anleitung(aus).startswith("PROBE – nicht an das Steuerbüro geben")
    assert not (tmp_path / "uebergaben.sqlite").exists()
    assert not (tmp_path / "uebergaben").exists()


def test_108_f002_leerer_ausgabeordner_ist_fehler_und_keine_echte_uebergabe(tmp_path, capsys):
    """Adversary F002: `-o ''` ist keine echte Übergabe: Ausgang 1, Meldung, nichts angelegt."""
    cfg, _ = _quartal_bestand(tmp_path)
    assert main(cfg + ["datev-uebergabe", "--quartal", "2026-4", "-o", ""]) == 1
    assert capsys.readouterr().err.strip()
    assert not (tmp_path / "uebergaben.sqlite").exists()
    assert not (tmp_path / "uebergaben").exists()


# ---- #140: belege zuordnen mit Sammel- und Teilzahlung (AC-10) ----------------------------------------------------

def _rechnung_pdf(firma: str, nummer: str, datum: str, betrag: str) -> bytes:
    from conftest import text_pdf

    return text_pdf([f"{firma} GmbH", "Erfundene Straße 4, 12345 Musterstadt", f"Rechnungsnummer: {nummer}",
                     f"Rechnungsdatum: {datum}", f"1 Leistung {betrag} €", "MwSt 19 %", f"Gesamtbetrag {betrag} €"])


def _zahlung_140(fid: str, betrag: float, name: str, zweck: str) -> dict:
    return {**_bewegung(fid, betrag, "Outgoing", "Completed", name), "description": zweck}


def _alle_zeilen(tmp_path) -> list:
    db = sqlite3.connect(tmp_path / "bewegungen.sqlite")
    try:
        return db.execute("SELECT * FROM zuordnung ORDER BY finom_id, sha256").fetchall()
    finally:
        db.close()


def test_140_ac10_zuordnen_eins_zu_eins_sammel_und_teil(tmp_path, capsys):
    # GIVEN eine Datenbank mit erfundenen Zahlungen: T1 (1:1), T4 (Sammelzahlung R-1001 + R-1002), T5 und T6 (Raten
    #       auf R-2001); T2 ist nicht erledigt, T3 hat keinen Beleg
    # WHEN belege zuordnen läuft, dann ein zweites Mal
    # THEN stehen alle erwarteten Zeilen in zuordnung, die Zahlungen sind nicht mehr offen, der zweite Lauf fügt nichts
    #      hinzu, und die Zeilen des ersten Laufs sind unverändert
    from belege import zuordnung

    cfg = _zuordnen_bestand(tmp_path)
    eingang = tmp_path / "eingang-140"
    eingang.mkdir()
    (eingang / "c.pdf").write_bytes(_rechnung_pdf("Muster Druck", "R-1001", "01.04.2026", "30,00"))
    (eingang / "d.pdf").write_bytes(_rechnung_pdf("Muster Druck", "R-1002", "02.04.2026", "20,00"))
    (eingang / "e.pdf").write_bytes(_rechnung_pdf("Nord Werkstatt", "R-2001", "01.04.2026", "300,00"))
    assert main(cfg + ["ordner", str(eingang)]) == 0
    bewegungen.Speicher(tmp_path / "bewegungen.sqlite").speichere([
        _zahlung_140("T4", 50.0, "Muster Druck GmbH", "Rechnungen R-1001 R-1002"),
        _zahlung_140("T5", 100.0, "Nord Werkstatt GmbH", "Rate 1 R-2001"),
        _zahlung_140("T6", 50.0, "Nord Werkstatt GmbH", "Rate 2 R-2001")], "2026-04-11T05:17:00+00:00")
    capsys.readouterr()
    vorher = _stand(tmp_path)

    assert main(cfg + ["zuordnen"]) == 0
    aus = capsys.readouterr().out
    assert AUSGABE.fullmatch(aus), aus
    assert aus == "5 Zahlungen geprüft, 5 neu zugeordnet, 5 insgesamt zugeordnet, 1 offen\n"
    assert sorted(_paare(tmp_path)) == [("T1", 11900, "name"), ("T4", 2000, "sammel-nummer"),
                                        ("T4", 3000, "sammel-nummer"), ("T5", 10000, "teil"), ("T6", 5000, "teil")]
    offen = zuordnung.lies_offene_zahlungen(tmp_path / "bewegungen.sqlite", "2026-01-01", "2026-12-31")
    assert [z["finom_id"] for z in offen] == ["T3"]
    erster_lauf = _alle_zeilen(tmp_path)

    assert main(cfg + ["zuordnen"]) == 0
    aus = capsys.readouterr().out
    assert AUSGABE.fullmatch(aus), aus
    assert aus == "5 Zahlungen geprüft, 0 neu zugeordnet, 5 insgesamt zugeordnet, 1 offen\n"
    assert _alle_zeilen(tmp_path) == erster_lauf
    assert _stand(tmp_path) == vorher  # Archiv und Index nur gelesen


# ---- #2: Bekannte Lieferanten sicher erkennen, „Stimmt so“ wirkt beim nächsten Beleg (AC-2, AC-4, AC-6, AC-7) -------

KOPF_2 = ("Konto;Beschriftung Konto;Datum;BU;Gegenkonto;Beschriftung Gegenkonto;Buchungstext;Belegfeld 1;"
          "Umsatz Soll;Umsatz Haben")
JETZT_2 = "2026-04-20T08:00:00+00:00"


def _kontoblatt_2(tmp_path, zeilen):
    (tmp_path / "kontoblatt.csv").write_bytes(("\n".join(["Kontoblatt erfunden;;;;;;;;;", KOPF_2, *zeilen]) + "\n")
                                              .encode("utf-8-sig"))


def _beleg_2(name: str, tag: str, nummer: str) -> bytes:
    from conftest import text_pdf

    return text_pdf([name, "Erfundene Straße 1, 54321 Erfundenhausen", "Rechnung an Beispielfirma",
                     "Erfundener Weg 1, 12345 Musterstadt", f"Rechnungsnummer: {nummer}", f"Rechnungsdatum: {tag}.04.2026",
                     "1 Leistung 119,00 €", "MwSt 19 %", "Gesamtbetrag 119,00 €"])


def _bestand_2(ordner, belege: dict, kontoblatt: list[str], erkennung: str = "") -> list[str]:
    ordner.mkdir(parents=True, exist_ok=True)
    (ordner / "config.toml").write_text(CONFIG + erkennung + '[zuordnung]\nab = "2026-04-01"\n'
                                        '[kontierung]\nkontoblatt = "kontoblatt.csv"\n', encoding="utf-8")
    _kontoblatt_2(ordner, kontoblatt)
    cfg = ["--config", str(ordner / "config.toml")]
    _einlegen_2(ordner, cfg, "eingang", belege)
    return cfg


def _einlegen_2(ordner, cfg, name: str, belege: dict) -> None:
    eingang = ordner / name
    eingang.mkdir()
    for datei, (aussteller, tag, nummer) in belege.items():
        (eingang / datei).write_bytes(_beleg_2(aussteller, tag, nummer))
    assert main(cfg + ["ordner", str(eingang)]) == 0


def _vorschlag_2(ordner, nummer: str) -> tuple:
    db = sqlite3.connect(ordner / "buchungen.sqlite")
    try:
        return db.execute("SELECT sha256, konto, gegenkonto, schluessel, stufe, gruende FROM vorschlag "
                          "WHERE rechnungsnummer = ?", (nummer,)).fetchone()
    finally:
        db.close()


MUP_KONTOBLATT = [
    "70030;MuP Service;05.01.2026;401;6600;Druckkosten;MuP;ERF-M1;;119,00",
    "70030;MuP Service;05.02.2026;401;6600;Druckkosten;MuP;ERF-M2;;119,00",
    "70031;Musterstadt Druck;06.01.2026;401;6400;Werbekosten;Musterstadt;ERF-S1;;119,00",
    "70031;Musterstadt Druck;06.02.2026;401;6400;Werbekosten;Musterstadt;ERF-S2;;119,00",
]


def test_2_ac2_kontieren_eigene_anschrift_aus_config_zaehlt_nie(tmp_path):
    belege = {"g.pdf": ("Ganz Anders KG", "07", "ERF-701")}
    mit = _bestand_2(tmp_path / "mit", belege, MUP_KONTOBLATT, '[erkennung]\nanschrift = ["Musterstadt"]\n')
    assert main(mit + ["kontieren"]) == 0
    _, konto, _, _, _, gruende = _vorschlag_2(tmp_path / "mit", "ERF-701")
    assert konto is None and json.loads(gruende) == ["Lieferant unbekannt"]
    ohne = _bestand_2(tmp_path / "ohne", belege, MUP_KONTOBLATT)  # AC-7: ohne anschrift wie bisher
    assert main(ohne + ["kontieren"]) == 0
    _, konto, _, _, _, gruende = _vorschlag_2(tmp_path / "ohne", "ERF-701")
    assert konto == 70031 and json.loads(gruende) == ["Lieferant nur im Belegtext"]


def test_2_ac4_stimmt_so_gilt_fuer_naechsten_beleg_derselben_schreibweise(tmp_path, capsys):
    from belege import buchungen

    kontoblatt = ["70020;Erfunden Druck GmbH;05.03.2026;401;6600;Druckkosten;Druck;ERF-E1;;119,00",
                  "70040;Alpha Software GmbH;05.03.2026;401;6300;Software;Alpha;ERF-A1;;119,00"]
    cfg = _bestand_2(tmp_path, {"e1.pdf": ("Erfunden Druck GmbH", "03", "ERF-501")}, kontoblatt)
    assert main(cfg + ["kontieren"]) == 0
    erster, konto, gegenkonto, schluessel, stufe, _ = _vorschlag_2(tmp_path, "ERF-501")
    assert (konto, gegenkonto, schluessel, stufe) == (70020, 6600, "401", "unsicher")  # nur 1 Buchung
    speicher = buchungen.Speicher(tmp_path / "buchungen.sqlite")
    assert speicher.entscheide(erster, 70020, 6600, "401", JETZT_2) is False  # „Stimmt so“, keine Regel

    # Ein zweiter Lieferant mit denselben Namenswörtern kommt dazu: der Name allein ist jetzt mehrdeutig.
    _kontoblatt_2(tmp_path, kontoblatt + ["70021;Erfunden Druck Service;06.03.2026;402;6610;Satz;Druck;ERF-E2;;107,00",
                                          "70021;Erfunden Druck Service;07.03.2026;402;6610;Satz;Druck;ERF-E3;;107,00"])
    _einlegen_2(tmp_path, cfg, "eingang2", {"e2.pdf": ("ERFUNDEN DRUCK GmbH.", "10", "ERF-502"),
                                            "e3.pdf": ("Erfunden Druck AG", "11", "ERF-503")})
    capsys.readouterr()
    assert main(cfg + ["kontieren"]) == 0
    assert capsys.readouterr().out == "3 Belege, 1 sicher, 0 wahrscheinlich, 1 unsicher, 1 entschieden\n"
    _, konto, gegenkonto, schluessel, stufe, gruende = _vorschlag_2(tmp_path, "ERF-502")
    assert (konto, gegenkonto, schluessel, stufe, json.loads(gruende)) == (70020, 6600, "401", "sicher", [])
    _, konto, _, _, stufe, gruende = _vorschlag_2(tmp_path, "ERF-503")  # AC-6: andere Schreibweise wie bisher
    assert (konto, stufe, json.loads(gruende)) == (None, "unsicher", ["Lieferant mehrdeutig"])


def test_2_ac7_config_anschrift_belegerkennung_unveraendert(tmp_path):
    from belege import config, erkennung

    (tmp_path / "ohne.toml").write_text(CONFIG, encoding="utf-8")
    assert config.lade(tmp_path / "ohne.toml").regeln.anschrift == []
    (tmp_path / "mit.toml").write_text(CONFIG + '[erkennung]\nempfaenger = ["Beispielfirma"]\n'
                                       'anschrift = ["Musterstadt", "Erfundener Weg"]\n', encoding="utf-8")
    regeln = config.lade(tmp_path / "mit.toml").regeln
    assert regeln.anschrift == ["Musterstadt", "Erfundener Weg"] and regeln.empfaenger == ["Beispielfirma"]
    ohne = erkennung.Regeln(empfaenger=["Beispielfirma"])
    texte = ["Rechnung Nr. 4711\nRechnung an: Andere Firma, Erfundener Weg 1, 12345 Musterstadt\nGesamtbetrag 119,00 €",
             "Rechnung Nr. 4712\nRechnung an: Beispielfirma, Erfundener Weg 1, 12345 Musterstadt\nGesamtbetrag 19,00 €"]
    for text in texte:
        urteile = [erkennung.beurteile("r.pdf", b"%PDF-1.4 erfunden", text, r, erkennung.Bekannt())
                   for r in (ohne, regeln)]
        assert urteile[0] == urteile[1], text


# ==== #9: Barbeleg wird erkannt und wie „privat bezahlt“ gebucht (docs/specs/fast/barbeleg-erkennen.md) ==============

KONTOBLATT_9 = [
    "70050;Kaffeehaus Erfunden GmbH;05.01.2026;402;6805;Bewirtung;Kaffeehaus;ERF-K1;;3,50",
    "70050;Kaffeehaus Erfunden GmbH;05.02.2026;402;6805;Bewirtung;Kaffeehaus;ERF-K2;;3,50",
    "10050;Erfundene Kundschaft AG;06.01.2026;;8400;Erlöse;Kundschaft;ERF-D1;119,00;",
    "10050;Erfundene Kundschaft AG;06.02.2026;;8400;Erlöse;Kundschaft;ERF-D2;119,00;",
]
KAFFEEHAUS_9 = "Kaffeehaus Erfunden GmbH"
KUNDSCHAFT_9 = "Erfundene Kundschaft AG"
JETZT_9 = "2026-04-25T08:00:00+00:00"


def _barbeleg_9(name: str, tag: str, nummer: str, bar: bool = True) -> bytes:
    """Erfundene Quittung über 3,50 € (7 %); mit `bar` steht „Bar bezahlt“ darauf."""
    from conftest import text_pdf

    return text_pdf([name, "Erfundene Straße 1, 54321 Erfundenhausen", "Rechnung an Beispielfirma",
                     "Erfundener Weg 1, 12345 Musterstadt", f"Rechnungsnummer: {nummer}", f"Rechnungsdatum: {tag}.04.2026",
                     "1 Kaffee 3,50 €", "MwSt 7 %", "Gesamtbetrag 3,50 €", *(["Bar bezahlt"] if bar else [])])


def _bestand_9(ordner, belege: dict, config: str = CONFIG) -> list[str]:
    """belege: {Dateiname: (Aussteller, Tag im April 2026, Rechnungsnummer, bar)}; Kontoblatt KONTOBLATT_9."""
    ordner.mkdir(parents=True, exist_ok=True)
    (ordner / "config.toml").write_text(config + '[zuordnung]\nab = "2026-04-01"\n'
                                        '[kontierung]\nkontoblatt = "kontoblatt.csv"\n', encoding="utf-8")
    _kontoblatt_2(ordner, KONTOBLATT_9)
    eingang = ordner / "eingang"
    eingang.mkdir()
    for datei, (aussteller, tag, nummer, bar) in belege.items():
        (eingang / datei).write_bytes(_barbeleg_9(aussteller, tag, nummer, bar))
    cfg = ["--config", str(ordner / "config.toml")]
    assert main(cfg + ["ordner", str(eingang)]) == 0
    return cfg


def _bezahlung_9(ordner) -> list[tuple]:
    """Alle Zeilen der Tabelle bezahlung (sha256, privat) in ihrer Reihenfolge; ohne Tabelle None."""
    db = sqlite3.connect(ordner / "buchungen.sqlite")
    try:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'bezahlung'").fetchone():
            return None
        return db.execute("SELECT sha256, privat FROM bezahlung ORDER BY rowid").fetchall()
    finally:
        db.close()


def _gebuchte_9(ordner) -> dict[str, dict]:
    """`gebuchte` für 2/2026, gebucht und offen zusammen, je SHA-256."""
    from datetime import date

    from belege import buchungen

    gebucht, offen = buchungen.Speicher(ordner / "buchungen.sqlite").gebuchte(date(2026, 4, 1), date(2026, 6, 30), {})
    return {g["sha256"]: g for g in gebucht + offen}


def test_bar_9_ac3_kontieren_markiert_barbeleg_eines_lieferanten(tmp_path, capsys):
    """AC-3: GIVEN ein erfundener Barbeleg eines bekannten Lieferanten, noch ohne Entscheidung WHEN `belege kontieren`
    läuft THEN steht er in `bezahlung` mit privat 1 und `gebuchte` liefert privat = 1."""
    cfg = _bestand_9(tmp_path, {"bar.pdf": (KAFFEEHAUS_9, "07", "ERF-901", True)})
    capsys.readouterr()
    assert main(cfg + ["kontieren"]) == 0
    assert KONTIEREN.fullmatch(capsys.readouterr().out)  # Ausgabe wie bisher
    sha, konto, gegenkonto, _, _, _ = _vorschlag_2(tmp_path, "ERF-901")
    assert (konto, gegenkonto) == (70050, 6805), "Vorschlag unverändert: Aufwand an Kreditor"
    assert _bezahlung_9(tmp_path) == [(sha, 1)]
    assert _gebuchte_9(tmp_path)[sha]["privat"] == 1
    assert main(cfg + ["kontieren"]) == 0
    assert _bezahlung_9(tmp_path) == [(sha, 1)], "zweiter Lauf schreibt keine neue Zeile"


def test_bar_9_ac4_zurueckgenommene_markierung_bleibt_zurueckgenommen(tmp_path):
    """AC-4: GIVEN derselbe Beleg, dessen Markierung der Betreiber danach zurücknimmt (`setze_privat` False) WHEN
    `belege kontieren` erneut läuft THEN bleibt er unmarkiert (keine neue Zeile)."""
    from belege import buchungen

    cfg = _bestand_9(tmp_path, {"bar.pdf": (KAFFEEHAUS_9, "07", "ERF-901", True)})
    assert main(cfg + ["kontieren"]) == 0
    sha = _vorschlag_2(tmp_path, "ERF-901")[0]
    assert _bezahlung_9(tmp_path) == [(sha, 1)]
    assert buchungen.Speicher(tmp_path / "buchungen.sqlite").setze_privat(sha, False, JETZT_9) is True
    assert main(cfg + ["kontieren"]) == 0
    assert _bezahlung_9(tmp_path) == [(sha, 1), (sha, 0)]
    assert _gebuchte_9(tmp_path)[sha]["privat"] == 0


def test_bar_9_ac5_entschiedener_barbeleg_bleibt_unberuehrt(tmp_path, capsys):
    """AC-5: GIVEN ein Barbeleg, der schon eine Entscheidung hat WHEN `belege kontieren` läuft THEN ändert sich nichts
    an `bezahlung`. Erfunden: der Beleg wurde entschieden, bevor es die Erkennung gab (keine Zeile in `bezahlung`)."""
    from belege import buchungen

    cfg = _bestand_9(tmp_path, {"bar.pdf": (KAFFEEHAUS_9, "07", "ERF-901", True)})
    assert main(cfg + ["kontieren"]) == 0
    sha = _vorschlag_2(tmp_path, "ERF-901")[0]
    buchungen.Speicher(tmp_path / "buchungen.sqlite").entscheide(sha, 70050, 6805, "402", JETZT_9)
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    db.execute("DELETE FROM bezahlung")  # Stand vor #9: entschieden, nie markiert
    db.commit()
    db.close()
    capsys.readouterr()
    assert main(cfg + ["kontieren"]) == 0
    assert capsys.readouterr().out == "1 Belege, 0 sicher, 0 wahrscheinlich, 0 unsicher, 1 entschieden\n"
    assert _bezahlung_9(tmp_path) == []
    assert _gebuchte_9(tmp_path)[sha]["privat"] == 0


def test_bar_9_ac6_beleg_ohne_barhinweis_bleibt_aufwand_an_kreditor(tmp_path):
    """AC-6: GIVEN ein Beleg ohne Barhinweis WHEN `belege kontieren` läuft THEN entsteht keine Zeile in `bezahlung` und
    die Buchung bleibt Aufwand an Kreditor. Daneben liegt ein Barbeleg, damit die Erkennung nachweislich läuft."""
    cfg = _bestand_9(tmp_path, {"karte.pdf": (KAFFEEHAUS_9, "08", "ERF-902", False),
                                "bar.pdf": (KAFFEEHAUS_9, "07", "ERF-901", True)})
    assert main(cfg + ["kontieren"]) == 0
    ohne, konto, gegenkonto, schluessel, _, _ = _vorschlag_2(tmp_path, "ERF-902")
    bar = _vorschlag_2(tmp_path, "ERF-901")[0]
    assert (konto, gegenkonto, schluessel) == (70050, 6805, "402")
    assert _bezahlung_9(tmp_path) == [(bar, 1)], "nur der Barbeleg ist markiert"
    g = _gebuchte_9(tmp_path)[ohne]
    assert (g["personenkonto"], g["gegenkonto"], g["privat"]) == (70050, 6805, 0)


def test_bar_9_ac8_debitor_beleg_mit_barhinweis_wird_nicht_markiert(tmp_path):
    """AC-8: GIVEN ein Debitor-Beleg mit Barhinweis WHEN `belege kontieren` läuft THEN wird nichts markiert. Daneben
    liegt ein Barbeleg eines Lieferanten, damit die Erkennung nachweislich läuft."""
    cfg = _bestand_9(tmp_path, {"kunde.pdf": (KUNDSCHAFT_9, "09", "ERF-903", True),
                                "bar.pdf": (KAFFEEHAUS_9, "07", "ERF-901", True)})
    assert main(cfg + ["kontieren"]) == 0
    kunde, konto, _, _, _, _ = _vorschlag_2(tmp_path, "ERF-903")
    bar = _vorschlag_2(tmp_path, "ERF-901")[0]
    assert konto == 10050, "Vorschlag ist ein Debitor"
    assert kunde not in {s for s, _ in _bezahlung_9(tmp_path)}
    assert _bezahlung_9(tmp_path) == [(bar, 1)]


def test_bar_9_ac9_alte_datenbank_ohne_tabelle_bezahlung(tmp_path, capsys):
    """AC-9: GIVEN eine `buchungen.sqlite` aus altem Stand ohne Tabelle `bezahlung` WHEN `belege kontieren` läuft
    THEN läuft es ohne Fehler und legt die Tabelle an (und markiert den noch offenen Barbeleg)."""
    cfg = _bestand_9(tmp_path, {"bar.pdf": (KAFFEEHAUS_9, "07", "ERF-901", True)})
    assert main(cfg + ["kontieren"]) == 0
    sha = _vorschlag_2(tmp_path, "ERF-901")[0]
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    db.execute("DROP TABLE bezahlung")
    db.commit()
    db.close()
    assert _bezahlung_9(tmp_path) is None
    capsys.readouterr()
    assert main(cfg + ["kontieren"]) == 0
    aus = capsys.readouterr()
    assert KONTIEREN.fullmatch(aus.out) and not aus.err
    assert _bezahlung_9(tmp_path) == [(sha, 1)]


# ---- #65: Der Firmenname aus [datev] mandantenname kommt bei den Vorschlägen an (ADR-0019) -------------------------

def _rechnung_595(empfaenger: str, nummer: str) -> bytes:
    from conftest import text_pdf

    return text_pdf(["Beispiel Software GmbH", "Erfundene Straße 1, 12345 Musterstadt", f"An: {empfaenger}, Erfundener Weg 7",
                     f"Rechnungsnummer: {nummer}", "Rechnungsdatum: 03.04.2026", "1 Lizenz 595,00 €", "MwSt 19 %",
                     "Gesamtbetrag 595,00 €"])


def _bestand_65(tmp_path, datev: str) -> list[str]:
    (tmp_path / "config.toml").write_text(CONFIG + '[zuordnung]\nab = "2026-04-01"\n[kontierung]\n'
                                          'kontoblatt = "kontoblatt.csv"\n' + datev, encoding="utf-8")
    kopf = ("Konto;Beschriftung Konto;Datum;BU;Gegenkonto;Beschriftung Gegenkonto;Buchungstext;Belegfeld 1;"
            "Umsatz Soll;Umsatz Haben")
    (tmp_path / "kontoblatt.csv").write_bytes(("\n".join([kopf, *KONTOBLATT_96]) + "\n").encode("utf-8-sig"))
    (tmp_path / "eingang").mkdir()
    (tmp_path / "eingang" / "firma.pdf").write_bytes(_rechnung_595("Muster Handel GmbH", "ERF-11"))
    (tmp_path / "eingang" / "person.pdf").write_bytes(_rechnung_595("Erika Beispiel", "ERF-12"))
    return ["--config", str(tmp_path / "config.toml")]


MIT_UND_OHNE_NAMEN = pytest.mark.parametrize("datev, person", [
    ('[datev]\nmandantenname = "Muster Handel GmbH"\n', ("", ["nicht auf die Firma ausgestellt"])),
    ('[datev]\nkontenrahmen = "SKR04"\n', ("401", []))])  # ohne Eintrag zählt auch der Vorgabewert nicht (AC-6)


@MIT_UND_OHNE_NAMEN
def test_65_vorschlagen_kennt_den_firmennamen(tmp_path, capsys, datev, person):
    cfg = _bestand_65(tmp_path, datev)
    dateien = [str(tmp_path / "eingang" / n) for n in ("firma.pdf", "person.pdf")]
    assert main(cfg + ["vorschlagen", "--kontoblatt", str(tmp_path / "kontoblatt.csv"), *dateien]) == 0
    v = [json.loads(z)["vorschlag"] for z in capsys.readouterr().out.splitlines()]
    assert [(x["schluessel"], x.get("gruende", [])) for x in v] == [("401", []), person]


@MIT_UND_OHNE_NAMEN
def test_65_kontieren_kennt_den_firmennamen(tmp_path, datev, person):
    cfg = _bestand_65(tmp_path, datev)
    assert main(cfg + ["ordner", str(tmp_path / "eingang")]) == 0
    assert main(cfg + ["kontieren"]) == 0
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    try:
        zeilen = db.execute("SELECT dateiname, schluessel, gruende, stufe FROM vorschlag ORDER BY dateiname").fetchall()
    finally:
        db.close()
    assert [(n, s, json.loads(g)) for n, s, g, _ in zeilen] == [("firma.pdf", "401", []), ("person.pdf", *person)]
    assert [z[3] for z in zeilen] == ["wahrscheinlich", "unsicher" if person[1] else "wahrscheinlich"]


# ---- #153: belege gmail --rueckwirkend (AC-1 bis AC-4, AC-6) -------------------------------------------------------

AB_153 = '[zuordnung]\nab = "2027-01-01"\n'
SUCHE_153 = "label:Belege has:attachment after:"


def _suchen_153(tag: str) -> set[str]:
    """Beide Suchläufe mit demselben Zeitraum: Anhänge und (#154, Vorgabe an) Mails ohne Anhang."""
    from belege import config

    return {SUCHE_153 + tag, f"{config.SUCHE_MAIL} after:{tag}"}
BEGINN_153, SPAETER_153 = "2027-01-20T05:17:00+00:00", "2027-01-20T05:42:00+00:00"


def _postfach_153(tmp_path, monkeypatch, anhaenge: dict, letzter_lauf: str | None = None, config: str = CONFIG + AB_153):
    """Erfundenes Postfach (je Anhang eine Mail) und Stand des letzten Laufs. Die Uhr steht auf BEGINN_153 und
    springt mit der ersten Suche auf SPAETER_153: so ist Beginn und Ende des Laufs zu unterscheiden."""
    from belege import cli
    from test_gmail import FakeGmail, b64, nachricht

    def mail(name: str, daten: bytes) -> dict:
        return nachricht(f"Mail mit {name}", [{"partId": "1", "mimeType": "application/pdf", "filename": name,
                                               "body": {"data": b64(daten)}}])

    uhr = {"jetzt": BEGINN_153}

    class Postfach(FakeGmail):
        def list(self, userId, q, pageToken=None):
            uhr["jetzt"] = SPAETER_153
            return super().list(userId, q, pageToken)

    (tmp_path / "config.toml").write_text(config, encoding="utf-8")
    zustand = {"gmail_letzter_lauf": letzter_lauf} if letzter_lauf else {}
    (tmp_path / "zustand.json").write_text(json.dumps(zustand), encoding="utf-8")
    service = Postfach({f"m-{n}": mail(n, d) for n, d in anhaenge.items()}, {})
    service.lege_ein = lambda name, daten: service.nachrichten.update({f"m-{name}": mail(name, daten)})
    monkeypatch.setattr(cli.kern, "jetzt_utc", lambda: uhr["jetzt"])
    monkeypatch.setattr(cli.gmail, "verbinde", lambda *a, **k: service)
    return ["--config", str(tmp_path / "config.toml")], service


def _zustand_153(tmp_path) -> dict:
    return json.loads((tmp_path / "zustand.json").read_text(encoding="utf-8"))


def _sha_153(daten: bytes) -> str:
    return hashlib.sha256(daten).hexdigest()


def _scan_153(kennung: str) -> bytes:
    """PDF fast ohne Text: für die Erkennung ein unklarer Anhang."""
    from conftest import text_pdf

    return text_pdf([kennung])


@pytest.mark.parametrize("letzter_lauf", ["2027-01-15T05:17:00+00:00", "2026-11-15T05:17:00+00:00", None],
                         ids=["letzter-lauf-juenger", "letzter-lauf-aelter", "noch-kein-lauf"])
def test_153_ac1_sucht_ab_vortag_des_startdatums(tmp_path, monkeypatch, letzter_lauf):
    # GIVEN [zuordnung] ab = 2027-01-01 und ein beliebiger Stand des letzten Laufs
    cfg, service = _postfach_153(tmp_path, monkeypatch, {"rechnung.pdf": _rechnung_pdf(
        "Muster Druck", "ERF-1", "02.01.2027", "42,00")}, letzter_lauf)
    # WHEN der Nachlauf läuft
    assert main(cfg + ["gmail", "--rueckwirkend"]) == 0
    # THEN sucht Gmail ab dem Vortag (hier über den Jahreswechsel)
    assert set(service.suchen) == _suchen_153("2026/12/31")


def test_153_ac2_wiederholter_nachlauf_verdoppelt_nichts(tmp_path, monkeypatch):
    # GIVEN nach einem täglichen Lauf ist ein Anhang archiviert, einer weggelassen, einer offen
    rechnung = _rechnung_pdf("Muster Druck", "ERF-1", "02.01.2027", "42,00")
    weg, offen = _scan_153("Scan A"), _scan_153("Scan B")
    cfg, service = _postfach_153(tmp_path, monkeypatch, {"rechnung.pdf": rechnung, "weg.pdf": weg, "offen.pdf": offen},
                                 "2027-01-15T05:17:00+00:00")
    assert main(cfg + ["gmail"]) == 0
    assert main(cfg + ["entscheiden", "--weglassen", _sha_153(weg)[:12]]) == 0
    archiv_vorher, merkliste_vorher = _stand(tmp_path), _zustand_153(tmp_path)["anhaenge"]
    assert {h: a["stand"] for h, a in merkliste_vorher.items()} == {_sha_153(weg): "weglassen", _sha_153(offen): "offen"}
    assert [e.sha256 for e in manifest.lese_index(tmp_path / "manifest.jsonl")] == [_sha_153(rechnung)]

    # WHEN der Nachlauf läuft, THEN bleibt alles, wie es war
    assert main(cfg + ["gmail", "--rueckwirkend"]) == 0
    assert _stand(tmp_path) == archiv_vorher
    assert _zustand_153(tmp_path)["anhaenge"] == merkliste_vorher

    # WHEN er noch zweimal läuft und dabei beim ersten Mal einen bisher verpassten Beleg findet
    verpasst = _rechnung_pdf("Beispiel Software", "ERF-2", "03.01.2027", "119,00")
    service.lege_ein("verpasst.pdf", verpasst)
    assert main(cfg + ["gmail", "--rueckwirkend"]) == 0
    archiv_mit_verpasstem = _stand(tmp_path)
    assert main(cfg + ["gmail", "--rueckwirkend"]) == 0
    # THEN kommt nur dieser eine Beleg genau einmal hinzu, die Entscheidungen bleiben
    assert _stand(tmp_path) == archiv_mit_verpasstem
    assert [e.sha256 for e in manifest.lese_index(tmp_path / "manifest.jsonl")] == [_sha_153(rechnung), _sha_153(verpasst)]
    assert _zustand_153(tmp_path)["anhaenge"] == merkliste_vorher


@pytest.mark.parametrize("config, zusatz, stichworte", [
    (CONFIG, [], ["[zuordnung]", "ab"]),
    (CONFIG + AB_153, ["--seit", "2026-12-01"], ["--seit", "--rueckwirkend"]),
    (CONFIG + AB_153, ["--seit", ""], ["--seit", "--rueckwirkend"]),
], ids=["ohne-startdatum", "mit-seit", "mit-leerem-seit"])
def test_153_ac3_abbruch_ohne_zugriff(tmp_path, monkeypatch, capsys, config, zusatz, stichworte):
    from belege import cli

    # GIVEN [zuordnung] ab fehlt, oder --seit steht zusätzlich da
    cfg, service = _postfach_153(tmp_path, monkeypatch, {"rechnung.pdf": _rechnung_pdf(
        "Muster Druck", "ERF-1", "02.01.2027", "42,00")}, "2027-01-15T05:17:00+00:00", config)
    zustand_vorher, zugriffe = (tmp_path / "zustand.json").read_bytes(), []
    monkeypatch.setattr(cli.gmail, "verbinde", lambda *a, **k: zugriffe.append("gmail") or service)
    oeffne = cli.archiv_mod.oeffne
    monkeypatch.setattr(cli.archiv_mod, "oeffne", lambda k: zugriffe.append("archiv") or oeffne(k))
    # WHEN der Nachlauf startet (Abbruch als Rückgabewert oder durch die Befehlszeilenprüfung)
    try:
        rc = main(cfg + ["gmail", "--rueckwirkend", *zusatz])
    except SystemExit as ex:
        rc = ex.code
    # THEN bricht er mit verständlicher Meldung ab, ohne Gmail, Archiv oder Stand anzufassen
    fehler = capsys.readouterr().err
    assert rc == 2
    assert "unrecognized arguments" not in fehler
    meldung = fehler.strip().splitlines()[-1]
    assert all(s in meldung for s in stichworte), meldung
    assert zugriffe == [] and service.suchen == []
    assert (tmp_path / "zustand.json").read_bytes() == zustand_vorher
    assert not (tmp_path / "manifest.jsonl").exists()


def test_153_ac4_ohne_schalter_sucht_wie_bisher(tmp_path, monkeypatch):
    # GIVEN [zuordnung] ab ist gesetzt und der letzte Lauf war am 15.01.2027
    cfg, service = _postfach_153(tmp_path, monkeypatch, {"offen.pdf": _scan_153("Scan A")}, "2027-01-15T05:17:00+00:00")
    # WHEN der tägliche Lauf ohne die neue Angabe läuft
    assert main(cfg + ["gmail", "--ohne-browser"]) == 0
    # THEN sucht er seit dem letzten Lauf mit drei Tagen Überlappung und setzt den Stand auf seinen Beginn
    assert set(service.suchen) == _suchen_153("2027/01/12")
    assert _zustand_153(tmp_path)["gmail_letzter_lauf"] == BEGINN_153


@pytest.mark.parametrize("letzter_lauf", ["2027-01-15T05:17:00+00:00", None], ids=["nach-taeglichem-lauf", "noch-kein-lauf"])
def test_153_ac4_nachlauf_setzt_stand_auf_seinen_beginn(tmp_path, monkeypatch, letzter_lauf):
    # GIVEN ein Stand des letzten Laufs vor dem Nachlauf (oder noch keiner)
    cfg, service = _postfach_153(tmp_path, monkeypatch, {"offen.pdf": _scan_153("Scan A")}, letzter_lauf)
    # WHEN der Nachlauf läuft
    assert main(cfg + ["gmail", "--rueckwirkend"]) == 0
    # THEN steht der Stand auf dessen Beginn, nicht auf dem Suchbeginn und nicht auf dem Ende
    assert _zustand_153(tmp_path)["gmail_letzter_lauf"] == BEGINN_153
    # und der nächste tägliche Lauf sucht wieder nur mit Überlappung
    service.suchen.clear()
    assert main(cfg + ["gmail"]) == 0
    assert set(service.suchen) == _suchen_153("2027/01/17")


def test_153_ac6_beleg_ins_archiv_unklarer_anhang_offen(tmp_path, monkeypatch, capsys):
    # GIVEN erfundene Mails: eine mit erkennbarem Beleg, eine mit unklarem Anhang
    rechnung, unklar = _rechnung_pdf("Muster Druck", "ERF-1", "02.01.2027", "42,00"), _scan_153("Scan A")
    cfg, _ = _postfach_153(tmp_path, monkeypatch, {"rechnung.pdf": rechnung, "unklar.pdf": unklar},
                           "2027-01-15T05:17:00+00:00")
    # WHEN der Nachlauf läuft
    assert main(cfg + ["gmail", "--rueckwirkend"]) == 0
    # THEN liegt der Beleg unverändert im Archiv und im Index, der unklare Anhang nur unter den offenen
    archiv = LokalesArchiv(tmp_path / "archiv")
    assert archiv.lese(dokument_schluessel(_sha_153(rechnung))) == rechnung
    assert not archiv.existiert(dokument_schluessel(_sha_153(unklar)))
    assert [(e.sha256, e.quelle) for e in manifest.lese_index(tmp_path / "manifest.jsonl")] == [(_sha_153(rechnung), "gmail")]
    merkliste = _zustand_153(tmp_path)["anhaenge"]
    assert {h: (a["stand"], a["dateiname"]) for h, a in merkliste.items()} == {_sha_153(unklar): ("offen", "unklar.pdf")}
    assert "1 Anhänge offen" in capsys.readouterr().out


# ---- #156: belege zuordnen mit DATEV-Bestand (AC-1, AC-2, AC-5, AC-6) ------------------------------------------------


def _mit_datev_bestand(tmp_path) -> list[str]:
    from conftest import text_pdf

    cfg = _zuordnen_bestand(tmp_path)
    with (tmp_path / "config.toml").open("a", encoding="utf-8") as f:
        f.write('[erkennung]\nbestand = "bestand"\n')
    ordner = tmp_path / "bestand" / "2026"
    ordner.mkdir(parents=True)
    (ordner / "hosting.pdf").write_bytes(text_pdf(["Beispiel Hosting GmbH", "Erfundene Straße 3, 12345 Musterstadt",
                                                   "Rechnungsdatum: 06.04.2026", "1 Server 23,80 €", "MwSt 19 %",
                                                   "Gesamtbetrag 23,80 €"]))
    (ordner / "software-kopie.pdf").write_bytes(text_pdf(["Beispiel Software GmbH", "Erfundene Straße 1, 12345 Musterstadt",
                                                          "Rechnungsdatum: 03.04.2026", "1 Lizenz (Kopie) 119,00 €",
                                                          "MwSt 19 %", "Gesamtbetrag 119,00 €"]))
    bewegungen.Speicher(tmp_path / "bewegungen.sqlite").speichere([
        _bewegung("T4", 23.8, "Outgoing", "Completed", "Beispiel Hosting GmbH"),
        _bewegung("T5", 77.0, "Outgoing", "Completed", "Niemand Bekanntes")], "2026-04-11T05:17:00+00:00")
    return cfg


def _deckung(tmp_path) -> list:
    db = sqlite3.connect(tmp_path / "bewegungen.sqlite")
    try:
        return db.execute("SELECT finom_id, betrag, regel FROM datev_deckung ORDER BY finom_id").fetchall()
    finally:
        db.close()


def _bestand_stand(tmp_path) -> dict:
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in (tmp_path / "bestand").rglob("*") if p.is_file()}


def test_156_ac1_ac2_ac6_zuordnen_mit_bestand_zweimal(tmp_path, capsys):
    from belege import zuordnung

    cfg = _mit_datev_bestand(tmp_path)
    capsys.readouterr()
    vorher, bestand_vorher = _stand(tmp_path), _bestand_stand(tmp_path)
    assert main(cfg + ["zuordnen"]) == 0
    aus = capsys.readouterr().out
    assert "1 bei DATEV gedeckt (1 neu)" in aus and "2 offen" in aus  # T3 (Eingang) und T5
    assert _paare(tmp_path) == [("T1", 11900, "name")]  # Archiv-Zuordnung unverändert, Kopie im Bestand bleibt außen vor
    assert _deckung(tmp_path) == [("T4", 2380, "name")]
    offen = [z["finom_id"] for z in zuordnung.lies_offene_zahlungen(tmp_path / "bewegungen.sqlite", "2026-01-01", "2026-12-31")]
    assert offen == ["T3", "T5"]
    assert main(cfg + ["zuordnen"]) == 0
    aus = capsys.readouterr().out
    assert "1 bei DATEV gedeckt (0 neu)" in aus and "0 neu zugeordnet" in aus
    assert _deckung(tmp_path) == [("T4", 2380, "name")] and _paare(tmp_path) == [("T1", 11900, "name")]
    assert _stand(tmp_path) == vorher and _bestand_stand(tmp_path) == bestand_vorher


def test_156_ac5_ohne_bestand_wie_bisher(tmp_path, capsys):
    cfg = _zuordnen_bestand(tmp_path)
    capsys.readouterr()
    assert main(cfg + ["zuordnen"]) == 0
    assert AUSGABE.fullmatch(capsys.readouterr().out)
    db = sqlite3.connect(tmp_path / "bewegungen.sqlite")
    try:
        assert "datev_deckung" not in {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    finally:
        db.close()



# ---- #168: Regel „eindeutig“ auch für die DATEV-Deckung (AC-8, Spec docs/specs/fast/zuordnung-namensbruecke.md) -------
# Erfunden: Konto „Bahn Vertrieb GmbH“, Bestandsdatei „Ostwind Fernverkehr AG“ einen Tag vor dem Zahltag (10.04.2026).


def _mit_bestand_168(tmp_path, konkurrenz: bool = False) -> list[str]:
    from conftest import text_pdf

    cfg = _zuordnen_bestand(tmp_path)
    with (tmp_path / "config.toml").open("a", encoding="utf-8") as f:
        f.write('[erkennung]\nbestand = "bestand"\n')
    ordner = tmp_path / "bestand" / "2026"
    ordner.mkdir(parents=True)
    (ordner / "fahrt.pdf").write_bytes(text_pdf(["Ostwind Fernverkehr AG", "Erfundene Straße 4, 12345 Musterstadt",
                                                 "Rechnungsdatum: 09.04.2026", "1 Fahrkarte 64,00 €", "MwSt 19 %",
                                                 "Gesamtbetrag 64,00 €"]))
    if konkurrenz:  # Archiv-Beleg gleichen Betrags, 40 Tage vor dem Zahltag (im weiten Fenster)
        eingang = tmp_path / "eingang-168"
        eingang.mkdir()
        (eingang / "andere.pdf").write_bytes(text_pdf(["Andere Firma AG", "Erfundene Straße 5, 12345 Musterstadt",
                                                       "Rechnungsdatum: 01.03.2026", "1 Ware 64,00 €", "MwSt 19 %",
                                                       "Gesamtbetrag 64,00 €"]))
        assert main(cfg + ["ordner", str(eingang)]) == 0
    bewegungen.Speicher(tmp_path / "bewegungen.sqlite").speichere([
        _bewegung("T6", 64.0, "Outgoing", "Completed", "Bahn Vertrieb GmbH")], "2026-04-11T05:17:00+00:00")
    return cfg


def test_168_ac8_eindeutige_bestandsdatei_deckt_die_zahlung(tmp_path, capsys):
    cfg = _mit_bestand_168(tmp_path)
    capsys.readouterr()
    assert main(cfg + ["zuordnen"]) == 0
    assert _deckung(tmp_path) == [("T6", 6400, "eindeutig")]
    assert ("T1", 11900, "name") in _paare(tmp_path) and all(p[0] != "T6" for p in _paare(tmp_path))


def test_168_ac8_konkurrierender_archiv_beleg_laesst_die_zahlung_offen(tmp_path, capsys):
    from belege import zuordnung

    cfg = _mit_bestand_168(tmp_path, konkurrenz=True)
    capsys.readouterr()
    assert main(cfg + ["zuordnen"]) == 0
    assert _deckung(tmp_path) == [] and all(p[0] != "T6" for p in _paare(tmp_path))
    offen = [z["finom_id"] for z in zuordnung.lies_offene_zahlungen(tmp_path / "bewegungen.sqlite", "2026-01-01", "2026-12-31")]
    assert "T6" in offen



# ==== #163: belege relevanz und --messen (docs/specs/eingang/unklare-anhaenge-relevanz.md), AC-5, 7, 8, 12, 13 =====
# Erfundene Merkliste und Gmail-Attrappe (conftest.Merkliste); `claude -p` ist immer eine Attrappe (conftest.FakeClaude).

def _merkliste_163(tmp_path, monkeypatch, anhaenge, zusatz: str = ""):
    from conftest import Merkliste

    from belege import cli

    m = Merkliste(tmp_path / "m163", anhaenge)
    if zusatz:
        with open(m.config_pfad, "a", encoding="utf-8") as f:
            f.write(zusatz)
    monkeypatch.setattr(cli.gmail, "verbinde", lambda *a, **k: m.service)
    return ["--config", m.config_pfad], m


def _claude_163(monkeypatch, antwort=None):
    from conftest import FakeClaude

    from belege import relevanz

    claude = FakeClaude(antwort)
    monkeypatch.setattr(relevanz, "rufe", claude)
    return claude


def _gruss_oder_moeglich():
    from conftest import GRUSS_BEGRUENDUNG, claude_antwort, nach_betreff

    return nach_betreff({"Weihnachtsgrüße": claude_antwort("sicher_irrelevant", GRUSS_BEGRUENDUNG)})


def test_relevanz_ac7_offene_einmal_nachbeurteilen(tmp_path, monkeypatch, capsys):
    from conftest import GRUSS_BEGRUENDUNG, gruss_anhang, vorschlag_anhang

    # GIVEN zwei offene Einträge ohne Marke, Modell und Zeitgrenze aus config.toml
    cfg, m = _merkliste_163(tmp_path, monkeypatch, [gruss_anhang(), vorschlag_anhang()],
                            '[relevanz]\nmodell = "haiku"\nzeitgrenze = 7\n')
    claude = _claude_163(monkeypatch, _gruss_oder_moeglich())
    # WHEN belege relevanz läuft
    assert main(cfg + ["relevanz"]) == 0
    # THEN ist die Grußmail weggelassen, der Rechnungsvorschlag offen mit Marke, das Archiv unverändert
    anhaenge = m.zustand()["anhaenge"]
    gruss, vorschlag = anhaenge[m.sha("IMG_1.jpg")], anhaenge[m.sha("rechnungsvorschlag.pdf")]
    assert (gruss["stand"], gruss["automatisch"], gruss["modell_grund"]) == ("weglassen", True, GRUSS_BEGRUENDUNG)
    assert gruss["entschieden_am"] and gruss["relevanz_geprueft"]
    assert vorschlag["stand"] == "offen" and vorschlag["relevanz_geprueft"] and not vorschlag.get("automatisch")
    assert m.archiv_dateien() == [] and m.index() == []
    assert len(claude.aufrufe) == 2
    assert all(a.zeitgrenze == 7 and a.befehl[a.befehl.index("--model") + 1] == "haiku" for a in claude.aufrufe)
    # ein zweiter Lauf fragt nicht erneut
    assert main(cfg + ["relevanz"]) == 0 and len(claude.aufrufe) == 2


def test_relevanz_ac8_hoechstens_max_je_lauf(tmp_path, monkeypatch):
    from conftest import anhang, vorschlag_anhang

    scans = [anhang(f"scan-{i}.pdf", von="Beispiel Werkstatt GmbH <auftrag@werkstatt.beispiel>", betreff=f"Auftrag {i}",
                    datum=f"2026-12-1{i}", grund="Scan ohne lesbaren Text") for i in (1, 2)]
    cfg, m = _merkliste_163(tmp_path, monkeypatch, [vorschlag_anhang(), *scans], "[relevanz]\nmax_je_lauf = 2\n")
    claude = _claude_163(monkeypatch)  # immer „moeglich“

    def markiert():
        return sum(1 for a in m.zustand()["anhaenge"].values() if a.get("relevanz_geprueft"))

    assert main(cfg + ["relevanz"]) == 0
    assert len(claude.aufrufe) == 2 and markiert() == 2  # der dritte bleibt ohne Marke
    assert all(a["stand"] == "offen" for a in m.zustand()["anhaenge"].values())
    assert main(cfg + ["relevanz"]) == 0
    assert len(claude.aufrufe) == 3 and markiert() == 3  # der Rest beim nächsten Lauf
    assert main(cfg + ["relevanz"]) == 0 and len(claude.aufrufe) == 3


def test_relevanz_ac5_abgeschaltet_fragt_weder_gmail_noch_relevanz(tmp_path, monkeypatch):
    from conftest import gruss_anhang

    cfg, m = _merkliste_163(tmp_path, monkeypatch, [gruss_anhang()], "[relevanz]\naktiv = false\n")
    claude = _claude_163(monkeypatch, _gruss_oder_moeglich())
    assert main(cfg + ["gmail"]) == 0  # findet die Grußmail erneut: unklar
    assert main(cfg + ["relevanz"]) == 0
    assert claude.aufrufe == []
    e = m.zustand()["anhaenge"][m.sha("IMG_1.jpg")]
    assert e["stand"] == "offen" and "relevanz_geprueft" not in e and "automatisch" not in e


def test_relevanz_ac12_bericht_ohne_private_angaben(tmp_path, monkeypatch, capsys, caplog):
    import logging
    import subprocess

    from conftest import GRUSS_JPG, anhang

    caplog.set_level(logging.DEBUG)
    privat = anhang("Familienfest_Erika.jpg", von="Erika Mustermann <erika.mustermann@privat.example>",
                    betreff="Fotos vom Familienfest", datum="2026-12-26", grund="Bild, Text nicht lesbar",
                    daten=GRUSS_JPG + b"INHALT-GEHEIM-4711")
    cfg, m = _merkliste_163(tmp_path, monkeypatch, [privat])
    echo = "Familienfest_Erika.jpg erika.mustermann@privat.example Fotos vom Familienfest INHALT-GEHEIM-4711"
    _claude_163(monkeypatch, subprocess.TimeoutExpired(["claude", "-p", "Familienfest_Erika.jpg"], 120, output=echo))
    assert main(cfg + ["relevanz"]) == 0  # ein Modellfehler lässt den Lauf nicht scheitern
    aus = capsys.readouterr()
    gemeldet = "\n".join([aus.out, aus.err, caplog.text])
    for teil in ("Erika Mustermann", "erika.mustermann@privat.example", "Familienfest_Erika.jpg",
                 "Fotos vom Familienfest", "INHALT-GEHEIM-4711"):
        assert teil not in gemeldet, teil
    assert re.search(r"\d", aus.out)  # nur Zählungen
    e = m.zustand()["anhaenge"][m.sha("Familienfest_Erika.jpg")]
    assert e["stand"] == "offen" and "relevanz_geprueft" not in e


MESSEN_FIRMEN = ["Muster Druck", "Beispiel Software", "Erfundene Werkstatt", "Muster Hosting", "Beispiel Papier"]


def test_relevanz_ac13_messen_nur_zaehlungen_aendert_nichts(tmp_path, monkeypatch, capsys):
    from conftest import claude_antwort, nach_betreff

    # GIVEN 5 erfundene Beleg-Mails im Archiv und 5 erfundene Privatmails, vom Menschen weggelassen; die Stufe ist aus
    rechnungen = {f"rechnung-{i}.pdf": _rechnung_pdf(f, f"ERF-{i}", "02.01.2027", f"{i}9,00")
                  for i, f in enumerate(MESSEN_FIRMEN, 1)}
    privat = {f"privat-{i}.pdf": _scan_153(f"Privat {i}") for i in range(1, 6)}
    cfg, _ = _postfach_153(tmp_path, monkeypatch, {**rechnungen, **privat}, "2027-01-15T05:17:00+00:00",
                           CONFIG + "[relevanz]\naktiv = false\n")
    assert main(cfg + ["gmail"]) == 0
    assert len(manifest.lese_index(tmp_path / "manifest.jsonl")) == 5
    assert main(cfg + ["entscheiden", "--weglassen", *(_sha_153(d)[:12] for d in privat.values())]) == 0
    archiv_vorher, zustand_vorher = _stand(tmp_path), (tmp_path / "zustand.json").read_bytes()
    capsys.readouterr()
    # und ein Modell, das alle Privatmails und eine der Rechnungen weglassen würde
    irrelevant = claude_antwort("sicher_irrelevant", "Ohne Bezug zur Buchhaltung.")
    claude = _claude_163(monkeypatch, nach_betreff({"privat-": irrelevant, "rechnung-3.pdf": irrelevant}))
    # WHEN gemessen wird
    assert main(cfg + ["relevanz", "--messen"]) == 0
    # THEN nur Zählungen je Gruppe und Spalte, und nichts ist geändert
    aus = capsys.readouterr()
    gruppe_a = re.search(r"^Gruppe a\b.*$", aus.out, re.M)
    gruppe_b = re.search(r"^Gruppe b\b.*$", aus.out, re.M)
    assert gruppe_a and gruppe_b, aus.out
    assert "5 vorgelegt" in gruppe_a.group(0) and "Regel: 5 offen" in gruppe_a.group(0)
    assert "Modell: 1 weggelassen, 4 offen" in gruppe_a.group(0)
    assert "5 vorgelegt" in gruppe_b.group(0) and "Regel: 5 offen" in gruppe_b.group(0)
    assert "Modell: 5 weggelassen, 0 offen" in gruppe_b.group(0)
    for teil in ("rechnung-", "privat-", "Mail mit", "lieferant.example", *MESSEN_FIRMEN):
        assert teil not in aus.out + aus.err, teil
    assert len(claude.aufrufe) == 10
    assert _stand(tmp_path) == archiv_vorher and (tmp_path / "zustand.json").read_bytes() == zustand_vorher


# ==== #179: belege recherche --ablehnungen (docs/specs/fast/recherche-ablehnen.md, AC-6, AC-7) =========================
# Nur lesend, unabhängig von `[recherche] aktiv`, ohne Gmail. Je Stufe eine Zeile „<stufe>: <abgelehnt> von <vorgeschlagen>
# abgelehnt“ (erst „sicher“, dann „mittel“); nur Zahlen. `--seit JJJJ-MM-TT` zählt ab dem Datum.

def _recherche_179(tmp_path, zeilen: list[tuple]) -> None:
    """Datenbank `bewegungen.sqlite` neben der Zustandsdatei: (finom_id, sha256, stufe, zeitpunkt) als Fund der Recherche."""
    from belege import recherche

    db = sqlite3.connect(tmp_path / "bewegungen.sqlite")
    db.execute(recherche.TABELLE)
    for fid, sha, stufe, zeitpunkt in zeilen:
        z = {"finom_id": fid, "zeitpunkt": zeitpunkt, "ausgang": "fund", "quelle": "postfach", "sha256": sha,
             "sicherheit": 90, "stufe": stufe, "kandidaten_hash": "h-" + fid}
        db.execute(f"INSERT INTO recherche ({', '.join(recherche.FELDER)}) VALUES ({', '.join('?' * len(recherche.FELDER))})",
                   [z.get(f) for f in recherche.FELDER])
    db.commit()
    db.close()


def _ablehnungen_cli_179(tmp_path, namen: list[tuple], zeitpunkt: str) -> None:
    from belege import recherche

    db = sqlite3.connect(tmp_path / "bewegungen.sqlite")
    db.row_factory = sqlite3.Row
    zeilen = {(z["finom_id"], z["sha256"]): dict(z) for z in db.execute("SELECT * FROM recherche")}
    db.close()
    for fid, sha in namen:
        assert recherche.lehne_ab(tmp_path / "bewegungen.sqlite", zeilen[(fid, sha)], zeitpunkt=zeitpunkt) is True


def _ablehnungen_aufruf_179(tmp_path, monkeypatch, *args, recherche_abschnitt="") -> tuple[int, str]:
    from belege import cli

    (tmp_path / "config.toml").write_text(CONFIG + recherche_abschnitt, encoding="utf-8")
    monkeypatch.setattr(cli.gmail, "verbinde", lambda *a, **kw: pytest.fail("--ablehnungen darf Gmail nicht öffnen"))
    return main(["--config", str(tmp_path / "config.toml"), "recherche", "--ablehnungen", *args]), ""


def test_179_ac6_ablehnungen_zaehlt_je_stufe_nur_zahlen_nur_lesend(tmp_path, capsys, monkeypatch):
    zeilen = [(f"Z-{n}", f"{n}" * 64, "sicher", "2026-12-20T05:17:00+00:00") for n in range(1, 6)]
    zeilen += [(f"Z-{n}", f"{n}" * 64, "mittel", "2026-12-22T05:17:00+00:00") for n in (6, 7)]
    _recherche_179(tmp_path, zeilen)
    _ablehnungen_cli_179(tmp_path, [("Z-1", "1" * 64), ("Z-2", "2" * 64)], "2026-12-21T09:00:00+00:00")
    _ablehnungen_cli_179(tmp_path, [("Z-6", "6" * 64)], "2026-12-23T09:00:00+00:00")
    vorher = (tmp_path / "bewegungen.sqlite").read_bytes()
    # WHEN der Schalter `aktiv` aus ist (Vorgabe), THEN zählt der Befehl trotzdem
    code, _ = _ablehnungen_aufruf_179(tmp_path, monkeypatch)
    aus = capsys.readouterr().out
    assert code == 0
    assert "sicher: 2 von 5 abgelehnt" in aus and "mittel: 1 von 2 abgelehnt" in aus
    assert aus.index("sicher:") < aus.index("mittel:")
    assert not re.search(r"Z-\d|Muster|EUR|€", aus)  # nur Zahlen, keine Namen oder Beträge
    assert (tmp_path / "bewegungen.sqlite").read_bytes() == vorher  # nur lesend
    # WHEN --seit gesetzt ist, THEN zählt nur ab dem Datum (Vorschläge und Ablehnungen jeweils nach ihrem Zeitpunkt)
    code, _ = _ablehnungen_aufruf_179(tmp_path, monkeypatch, "--seit", "2026-12-22")
    aus = capsys.readouterr().out
    assert code == 0 and "sicher: 0 von 0 abgelehnt" in aus and "mittel: 1 von 2 abgelehnt" in aus


@pytest.mark.parametrize("bestand", ["keine_datei", "ohne_tabelle", "nur_transaktion"])
def test_179_ac6_ohne_datenbank_tabelle_oder_funde_nullen_erfolg_nichts_angelegt(tmp_path, capsys, monkeypatch, bestand):
    if bestand != "keine_datei":
        db = sqlite3.connect(tmp_path / "bewegungen.sqlite")
        if bestand == "nur_transaktion":
            db.execute("CREATE TABLE transaktion (finom_id)")
        db.commit()
        db.close()
    code, _ = _ablehnungen_aufruf_179(tmp_path, monkeypatch)
    aus = capsys.readouterr().out
    assert code == 0 and "sicher: 0 von 0 abgelehnt" in aus and "mittel: 0 von 0 abgelehnt" in aus
    assert (tmp_path / "bewegungen.sqlite").exists() == (bestand != "keine_datei")


def test_179_ac7_leere_schwellen_alles_schwach_zaehlung_null_ohne_fehler(tmp_path, capsys, monkeypatch):
    _recherche_179(tmp_path, [("Z-1", "1" * 64, "schwach", "2026-12-20T05:17:00+00:00"),
                              ("Z-2", "2" * 64, "schwach", "2026-12-20T05:17:00+00:00")])
    code, _ = _ablehnungen_aufruf_179(tmp_path, monkeypatch, recherche_abschnitt="[recherche]\naktiv = true\n")
    aus = capsys.readouterr().out
    assert code == 0 and "sicher: 0 von 0 abgelehnt" in aus and "mittel: 0 von 0 abgelehnt" in aus


# ==== #235: täglicher Lauf lädt Rechnungen hinter Links (docs/specs/fast/rechnung-per-link-laden.md) ==============

def test_235_taeglicher_lauf_uebergibt_den_linkabruf(tmp_path, monkeypatch):
    from belege import cli
    from belege.eingang import linkabruf

    cfg, _ = _postfach_153(tmp_path, monkeypatch, {}, None)
    gesehen, echt = [], cli.gmail.importiere
    monkeypatch.setattr(cli.gmail, "importiere", lambda *a, **k: gesehen.append(k) or echt(*a, **k))
    assert main(cfg + ["gmail"]) == 0
    assert [k.get("linkabruf") for k in gesehen] == [linkabruf.lade]


# ==== #249: belege entscheiden --nimm mit einem Link-Fall (docs/specs/fast/link-fall-zuordnen.md) ===================

def test_249_ac10_entscheiden_nimm_archiviert_datei_und_mail(tmp_path, capsys, monkeypatch):
    from conftest import LINK_249, RECHNUNG_249, TEXT_249, abruf_249, text_pdf
    from test_gmail import postfach_154

    from belege import cli
    from belege.eingang import linkabruf

    (tmp_path / "config.toml").write_text(
        '[archiv]\ntyp = "lokal"\npfad = "archiv"\n[index]\npfad = "m.jsonl"\nzustand = "z.json"\n', encoding="utf-8")
    service = postfach_154(m1=("Ihre Quittung", TEXT_249))
    h = hashlib.sha256(service.rohmails["m1"]).hexdigest()
    (tmp_path / "z.json").write_text(json.dumps({"anhaenge": {h: {
        "stand": "offen", "grund": "Rechnung per Link, nicht geladen", "dateiname": "Mail.eml", "datum": "2027-01-01",
        "von": "x", "betreff": "Ihre Quittung", "mail_id": "m1", "teil_id": "mail"}}}), encoding="utf-8")
    abruf = abruf_249(text_pdf(RECHNUNG_249))
    monkeypatch.setattr(cli.gmail, "verbinde", lambda *a, **k: service)
    monkeypatch.setattr(linkabruf, "lade", abruf)
    assert main(["--config", str(tmp_path / "config.toml"), "entscheiden", "--nimm", h[:12]]) == 0
    capsys.readouterr()
    eintraege = manifest.lese_index(tmp_path / "m.jsonl")
    assert sorted(e.quell_id for e in eintraege) == ["m1/link", "m1/mail"] and abruf.aufrufe == [LINK_249]
    assert json.loads((tmp_path / "z.json").read_text(encoding="utf-8"))["anhaenge"] == {}


def test_249_entscheiden_nimm_nicht_ladbarer_link_meldet_den_grund_ohne_traceback(tmp_path, capsys, monkeypatch):
    from conftest import TEXT_249, abruf_249
    from test_gmail import postfach_154

    from belege import cli, texte_de
    from belege.eingang import linkabruf

    (tmp_path / "config.toml").write_text(
        '[archiv]\ntyp = "lokal"\npfad = "archiv"\n[index]\npfad = "m.jsonl"\nzustand = "z.json"\n', encoding="utf-8")
    service = postfach_154(m1=("Ihre Quittung", TEXT_249))
    h = hashlib.sha256(service.rohmails["m1"]).hexdigest()
    zustand = json.dumps({"anhaenge": {h: {
        "stand": "offen", "grund": "Rechnung per Link, nicht geladen", "dateiname": "Mail.eml", "datum": "2027-01-01",
        "von": "x", "betreff": "Ihre Quittung", "mail_id": "m1", "teil_id": "mail"}}})
    (tmp_path / "z.json").write_text(zustand, encoding="utf-8")
    monkeypatch.setattr(cli.gmail, "verbinde", lambda *a, **k: service)
    monkeypatch.setattr(linkabruf, "lade", abruf_249())
    rc = main(["--config", str(tmp_path / "config.toml"), "entscheiden", "--nimm", h[:12]])
    aus = capsys.readouterr()
    assert rc != 0 and "Traceback" not in aus.err
    assert texte_de.TEXTE["link.fehler"].format(grund="Rechnung nur im Kundenportal") in aus.err
    assert json.loads((tmp_path / "z.json").read_text(encoding="utf-8")) == json.loads(zustand)  # Inhalt unverändert
    assert not (tmp_path / "m.jsonl").exists() and not list(tmp_path.glob("archiv/dokumente/*"))


# ==== #278: belege link-nachladen ===================================================================================

def _linkfall_278(tmp_path, monkeypatch):
    import fcntl  # noqa: F401  (Sperre in AC-10)

    from conftest import RECHNUNG_249, TEXT_249, abruf_249, text_pdf
    from test_gmail import eml

    from belege import zuordnung
    from belege.eingang import linkabruf

    monkeypatch.delenv("BELEGE_SPERRE_GEHALTEN", raising=False)
    (tmp_path / "config.toml").write_text(CONFIG, encoding="utf-8")
    roh = eml("Ihre Quittung", TEXT_249)
    nimm_auf(LokalesArchiv(tmp_path / "archiv"), roh, dateiname="Mail_2027-01-01_Ihre_Quittung.eml", quelle="gmail",
             quell_id="m1/mail", quell_info={"betreff": "Ihre Quittung"}, empfangen_am="2027-01-01T10:00:00+01:00",
             index_pfad=tmp_path / "manifest.jsonl")
    zuordnung.Speicher(tmp_path / "bewegungen.sqlite").speichere(
        {}, [("Z1", hashlib.sha256(roh).hexdigest(), 11900, "eindeutig")], "2027-01-02T05:17:00+00:00")
    abruf = abruf_249(text_pdf(RECHNUNG_249))
    monkeypatch.setattr(linkabruf, "lade", abruf)
    return ["--config", str(tmp_path / "config.toml")], abruf


def _stand_278(tmp_path) -> tuple:
    ordner = tmp_path / "archiv"
    archiv = {str(p.relative_to(ordner)): p.read_bytes() for p in sorted(ordner.rglob("*")) if p.is_file()}
    db = sqlite3.connect(tmp_path / "bewegungen.sqlite")
    zeilen = sorted(tuple(z) for z in db.execute("SELECT * FROM zuordnung"))
    db.close()
    return archiv, (tmp_path / "manifest.jsonl").read_bytes(), zeilen


def test_278_ac2_link_nachladen_trocken_ueber_den_befehl(tmp_path, capsys, monkeypatch):
    """AC-2: `belege link-nachladen --trocken` zeigt das Vorhaben und lässt Archiv, Index und Datenbank gleich."""
    cfg, abruf = _linkfall_278(tmp_path, monkeypatch)
    vorher = _stand_278(tmp_path)
    assert main(cfg + ["link-nachladen", "--trocken"]) == 0
    aus = capsys.readouterr().out
    assert "Mail_2027-01-01_Ihre_Quittung.eml" in aus and "nachgeladen, an 1 Zahlung(en)" in aus
    assert _stand_278(tmp_path) == vorher and len(abruf.aufrufe) == 1


def test_278_link_nachladen_echt_dann_schon_vollstaendig(tmp_path, capsys, monkeypatch):
    """Echter Lauf legt ab und ordnet zu; der zweite Lauf meldet „schon vollständig“ und ändert nichts."""
    cfg, abruf = _linkfall_278(tmp_path, monkeypatch)
    assert main(cfg + ["link-nachladen"]) == 0
    assert "nachgeladen, an 1 Zahlung(en)" in capsys.readouterr().out
    assert [e.quell_id for e in manifest.lese_index(tmp_path / "manifest.jsonl")] == ["m1/mail", "m1/link"]
    vorher = _stand_278(tmp_path)
    assert main(cfg + ["link-nachladen"]) == 0
    assert "schon vollständig" in capsys.readouterr().out
    assert _stand_278(tmp_path) == vorher and len(abruf.aufrufe) == 1


def test_438_still_meldet_abgelaufene_links_nicht_aber_neue(tmp_path, capsys, monkeypatch):
    """Im täglichen Lauf (--still) erscheinen nur Änderungen, nicht jeden Tag dieselben abgelaufenen Links."""
    from conftest import abruf_249

    from belege.eingang import linkabruf

    cfg, _ = _linkfall_278(tmp_path, monkeypatch)
    monkeypatch.setattr(linkabruf, "lade", abruf_249(None, "Rechnungslink abgelaufen"))
    vorher = _stand_278(tmp_path)
    assert main(cfg + ["link-nachladen", "--still"]) == 0
    aus = capsys.readouterr().out
    assert "nicht ladbar" not in aus and "abgelaufen" not in aus
    assert _stand_278(tmp_path) == vorher
    assert main(cfg + ["link-nachladen"]) == 0
    assert "nicht ladbar" in capsys.readouterr().out  # ohne --still wie bisher


def test_504_still_meldet_weggelassenes_nicht(tmp_path, capsys, monkeypatch):
    from belege import linkreparatur

    cfg, _ = _linkfall_278(tmp_path, monkeypatch)
    monkeypatch.setattr(linkreparatur, "nachladen", lambda *_a, **_k: [("Mail_erfunden.eml", "in BuHa weggelassen")])
    assert main(cfg + ["link-nachladen", "--still"]) == 0 and "weggelassen" not in capsys.readouterr().out
    assert main(cfg + ["link-nachladen"]) == 0 and "in BuHa weggelassen" in capsys.readouterr().out


def test_438_still_meldet_nachgeladenes(tmp_path, capsys, monkeypatch):
    cfg, _ = _linkfall_278(tmp_path, monkeypatch)
    assert main(cfg + ["link-nachladen", "--still"]) == 0
    assert "nachgeladen, an 1 Zahlung(en)" in capsys.readouterr().out


def test_278_ac10_link_nachladen_bei_belegter_sperre(tmp_path, capsys, monkeypatch):
    """AC-10: Sperre belegt → Meldung, Exit-Code ≠ 0, nichts abgerufen, nichts geändert."""
    import fcntl

    cfg, abruf = _linkfall_278(tmp_path, monkeypatch)
    vorher = _stand_278(tmp_path)
    with open(tmp_path / "lauf.lock", "w") as sperre:
        fcntl.flock(sperre, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert main(cfg + ["link-nachladen"]) != 0
    assert "lauf.lock ist belegt" in capsys.readouterr().err
    assert abruf.aufrufe == [] and _stand_278(tmp_path) == vorher


def test_373_auswahl_ohne_personenkonto(tmp_path, capsys, ubl_xml, monkeypatch):
    """Nach dem Kontieren mit einer Umbuchung Kreditor gegen Kreditor zeigt „Konto“ nur Sachkonten."""
    import sys

    from belege import buchungen

    monkeypatch.setattr(sys.modules[__name__], "KONTOBLATT_96", KONTOBLATT_96 + [
        "70001;Beispiel Software GmbH;10.03.2026;;70002;Andere Firma AG;Umbuchung;UMB-1;50,00;",
        "70002;Andere Firma AG;10.03.2026;;70001;Beispiel Software GmbH;Umbuchung;UMB-1;;50,00",
    ])
    cfg = _kontieren_bestand(tmp_path, ubl_xml)
    capsys.readouterr()
    assert main(cfg + ["kontieren"]) == 0
    assert capsys.readouterr().out == "2 Belege, 0 sicher, 1 wahrscheinlich, 1 unsicher, 0 entschieden\n"
    a = buchungen.Speicher(tmp_path / "buchungen.sqlite").auswahl()
    assert [k["nummer"] for k in a["konten"]] == [6300]
    assert {x["nummer"] for x in a["lieferanten"]} == {70001, 70002}  # #374: jeder Kreditor des Kontoblatts ist wählbar
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    try:
        assert db.execute("SELECT COUNT(*) FROM vorschlag WHERE gegenkonto >= 10000").fetchone()[0] == 0
    finally:
        db.close()


def test_kurzfassung_ac3_relevanz_fragt_gepruefte_und_hochgeladene_einmal_nach(tmp_path, monkeypatch, capsys):
    """#359: Schon geprüfte (auch in BuHa gegebene) offene Einträge ohne Kurzfassung fragt `belege relevanz` einmal nach;
    das Urteil wirkt dort nicht."""
    import json as _json

    from conftest import claude_antwort, pdf, vorschlag_anhang

    from belege import vorlage
    from belege.eingang import kern

    cfg, m = _merkliste_163(tmp_path, monkeypatch, [vorschlag_anhang()])
    zustand = m.zustand()
    zustand["anhaenge"][m.sha("rechnungsvorschlag.pdf")]["relevanz_geprueft"] = "2026-12-20T05:20:00+00:00"
    gegeben = pdf(text="Erfundene Quittung Beispiel Café")
    h = vorlage.merke_hochgeladen(zustand, vorlage.hochgeladen_ordner(m.konfig.zustand_pfad), gegeben, "quittung.pdf",
                                  "ohne Zahlung", "2026-12-27")
    kern.speichere_zustand(m.konfig.zustand_pfad, zustand)
    roh = _json.dumps({"urteil": "sicher_irrelevant", "begruendung": "Kein Bezug.", "kurzfassung": {"an": "Beispiel GmbH"},
                       "vorschlag": "Beleg ablegen."}, ensure_ascii=False)
    claude = _claude_163(monkeypatch, claude_antwort(roh=roh))
    assert main(cfg + ["relevanz"]) == 0
    anhaenge = m.zustand()["anhaenge"]
    for e in (anhaenge[m.sha("rechnungsvorschlag.pdf")], anhaenge[h]):
        assert e["stand"] == "offen" and "automatisch" not in e
        assert e["kurzfassung"] == {"an": "Beispiel GmbH"} and "vorschlag" not in e and e["kurzfassung_am"]  # #457
    assert len(claude.aufrufe) == 2
    assert main(cfg + ["relevanz"]) == 0 and len(claude.aufrufe) == 2  # ein zweiter Lauf fragt nicht wieder


def test_399_lauf_liest_gemerkte_hochgeladene_neu_vorschlag_mit_betrag(tmp_path, capsys):
    """Echter Weg: in BuHa gegebene Datei (zwei erfundene Fahrkarten) mit dem alten, leeren Auslesestand gemerkt; der Lauf
    (`zuordnen`) liest sie neu, danach steht sie an der Zahlung als Vorschlag mit gleichem Betrag. Archiv unberührt."""
    from test_auslesen import ZWEI_FAHRKARTEN

    from belege import config, dienst, vorlage, zuordnung

    cfg = _zuordnen_bestand(tmp_path)
    k = config.lade(tmp_path / "config.toml")
    zustand = {"anhaenge": {}}
    ordner = vorlage.hochgeladen_ordner(k.zustand_pfad)
    h = vorlage.merke_hochgeladen(zustand, ordner, ZWEI_FAHRKARTEN, "Unknown.pdf", "unklar", "2026-12-28", k.regeln)
    zustand["anhaenge"][h]["angaben"] = {"betrag": None, "datum": "2027-01-30", "aussteller": None, "nummer": None}
    andere = {"stand": "offen", "mail_id": "m1", "teil_id": "1", "dateiname": "x.pdf", "datum": "2026-12-01",
              "von": "a@b.example", "betreff": "x", "angaben": {"betrag": None, "datum": None}}
    zustand["anhaenge"]["f" * 64] = dict(andere)
    (tmp_path / "zustand.json").write_text(json.dumps(zustand), encoding="utf-8")
    vorher = _stand(tmp_path)
    capsys.readouterr()
    assert main(cfg + ["zuordnen"]) == 0
    assert AUSGABE.fullmatch(capsys.readouterr().out)
    nachher = json.loads((tmp_path / "zustand.json").read_text(encoding="utf-8"))
    assert nachher["anhaenge"][h]["angaben"]["betrag"] == 15000
    assert nachher["anhaenge"][h]["angaben"]["datum"] == "2026-10-02"
    assert nachher["anhaenge"][h]["angaben"]["positionen"] == [10000, 5000]
    assert nachher["anhaenge"]["f" * 64] == andere  # aus dem Postfach: nicht neu geholt
    assert _stand(tmp_path) == vorher
    zahlung = {"finom_id": "T9", "betrag": -15000, "datum": "2026-10-03", "gegenpartei": "MUSTERBAHN", "zweck": ""}
    kandidaten, gelernt = dienst._kandidaten(k, nachher)
    [v] = [v for v in zuordnung.vorschlaege(zahlung, kandidaten, gelernt) if v["sha256"] == h]
    assert "betrag" in v["gruende"]


@pytest.mark.parametrize("befehl, funktion", [
    (["recherche", "--messen"], "cmd_recherche"),
    (["recherche", "--ablehnungen"], "cmd_recherche"),
    (["relevanz", "--messen"], "cmd_relevanz"),
])
def test_434_lesende_befehle_nehmen_keine_laufsperre(tmp_path, monkeypatch, befehl, funktion):
    """#434: Eine Messung oder Zählung läuft auch bei belegter Sperre und blockiert BuHa nicht."""
    import fcntl

    from belege import cli

    monkeypatch.delenv("BELEGE_SPERRE_GEHALTEN", raising=False)
    (tmp_path / "config.toml").write_text(CONFIG, encoding="utf-8")
    monkeypatch.setattr(cli, funktion, lambda args, k: 0)
    with open(tmp_path / "lauf.lock", "w") as sperre:
        fcntl.flock(sperre, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert main(["--config", str(tmp_path / "config.toml")] + befehl) == 0
    # und umgekehrt: während einer Messung ist die Sperre frei für BuHa
    monkeypatch.setattr(cli, funktion, lambda args, k: _sperre_frei(tmp_path))
    assert main(["--config", str(tmp_path / "config.toml")] + befehl) == 0


def _sperre_frei(tmp_path) -> int:
    import fcntl

    with open(tmp_path / "lauf.lock", "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)  # wirft BlockingIOError, wenn der Befehl sie hielte
    return 0


def test_446_veralteter_zwischenstand_wird_neu_gelesen_und_zugeordnet(tmp_path):
    """#446: Ein Zwischenstand aus einem älteren Stand des Auslesens (hier: falscher Betrag, gespeichert unter dem alten
    Programmnamen) gilt nicht mehr: der Lauf liest den Beleg neu und ordnet ihn nach der neuen Lesart zu."""
    from belege import auslesen, zuordnung
    from belege.auslesen import Angaben

    cfg = _zuordnen_bestand(tmp_path)
    sha = next(e.sha256 for e in manifest.lese_index(tmp_path / "manifest.jsonl") if e.dateiname == "a.pdf")
    alt = Angaben(brutto=auslesen.Decimal("100.00"), aussteller="Beispiel Software GmbH", datum="2026-04-03")
    zuordnung.Speicher(tmp_path / "bewegungen.sqlite").speichere({sha: alt}, [], "2026-04-11T05:17:00+00:00")
    db = sqlite3.connect(tmp_path / "bewegungen.sqlite")
    db.execute("UPDATE beleg_angaben SET programm = ?", (zuordnung.PROGRAMM,))  # so liegt es heute auf dem Server
    db.commit()
    db.close()
    assert main(cfg + ["zuordnen"]) == 0
    assert ("T1", 11900, "name") in _paare(tmp_path) or ("T1", 11900, "eindeutig") in _paare(tmp_path)
    db = sqlite3.connect(tmp_path / "bewegungen.sqlite")
    stand = db.execute("SELECT programm, angaben FROM beleg_angaben WHERE sha256 = ?", (sha,)).fetchone()
    db.close()
    assert stand[0] == zuordnung.ANGABEN and json.loads(stand[1])["brutto"] == "119.00"
