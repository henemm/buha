import csv
import hashlib
import io
import os
import re
import shutil
import time as _time
import zipfile
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from lxml import etree

from belege.archiv import LokalesArchiv
from belege.config import DatevKonfig
from belege.datev import belegzip, extf, paket
from belege import texte_de
from belege.eingang.kern import nimm_auf

XSD = Path(__file__).parent / "xsd" / "Document_v050.xsd"
JETZT = datetime(2027, 1, 5, 10, 30, 0, 123000)


def kopf(**kw):
    werte = dict(beraternummer=1234567, mandantennummer=12345, wj_beginn=date(2026, 1, 1),
                 datum_von=date(2026, 12, 1), datum_bis=date(2026, 12, 31), erzeugt_am=JETZT,
                 exportiert_von="HENEMM GmbH")
    werte.update(kw)
    return extf.Kopf(**werte)


def zeilen(daten: bytes) -> list[list[str]]:
    text = daten.decode("cp1252")
    assert text.endswith("\r\n") and "\n" not in text.replace("\r\n", "")
    return list(csv.reader(io.StringIO(text), delimiter=";"))


def test_buchungsstapel_aufbau():
    guid = belegzip.guid_fuer("ab" * 32)
    b = extf.Buchung(umsatz=Decimal("23.80"), soll_haben="H", konto=1800, gegenkonto=6815, bu="9",
                     belegdatum=date(2026, 12, 2), belegfeld1="R-4711", buchungstext="Hosting „Dez“ ä",
                     beleg_guid=guid, leistungsdatum=date(2026, 12, 1), zusatz=[("Beleg-SHA256", "ab" * 32)])
    roh = extf.buchungsstapel(kopf(), [b])
    k, spalten, z = zeilen(roh)
    assert len(k) == 31 and len(spalten) == 125 and len(z) == 125
    assert k[:6] == ["EXTF", "700", "21", "Buchungsstapel", "13", "20270105103000123"]
    assert k[10:16] == ["1234567", "12345", "20260101", "4", "20261201", "20261231"]
    assert k[20] == "0", "nicht festschreiben"
    assert z[0] == "23,80" and z[1] == "H" and z[6] == "1800" and z[7] == "6815" and z[8] == "9"
    assert z[9] == "0212" and z[10] == "R-4711" and z[13] == "Hosting „Dez“ ä"
    assert z[19] == f'BEDI "{guid}"'
    assert z[spalten.index("Zusatzinformation – Art 1")] == "Beleg-SHA256"
    assert z[spalten.index("Leistungsdatum")] == "01122026"
    # Im Rohtext ist der Beleglink CSV-gerecht mit verdoppelten Anführungszeichen geschrieben
    assert f'"BEDI ""{guid}"""'.encode() in roh


def test_konto_wird_aufgefuellt():
    b = extf.Buchung(umsatz=Decimal("1"), soll_haben="S", konto=800, gegenkonto=70001,
                     belegdatum=date(2026, 12, 5))
    z = zeilen(extf.buchungsstapel(kopf(), [b]))[2]
    assert z[6] == "0800" and z[7] == "70001"


@pytest.mark.parametrize("aenderung,meldung", [
    (dict(belegdatum=date(2026, 11, 30)), "außerhalb"),
    (dict(belegfeld1="RE 2026_1"), "Belegfeld"),
    (dict(umsatz=Decimal("-5")), "positiv"),
    (dict(umsatz=Decimal("1.234")), "Nachkommastellen"),
    (dict(buchungstext="x" * 61), "60"),
    (dict(gegenkonto=123456), "länger"),
    (dict(soll_haben="X"), "Soll/Haben"),
])
def test_pruefungen(aenderung, meldung):
    werte = dict(umsatz=Decimal("10"), soll_haben="S", konto=1800, gegenkonto=4400,
                 belegdatum=date(2026, 12, 5))
    werte.update(aenderung)
    with pytest.raises(extf.ExportFehler, match=meldung):
        extf.buchungsstapel(kopf(), [extf.Buchung(**werte)])


def test_stapel_nur_ein_wirtschaftsjahr():
    with pytest.raises(extf.ExportFehler, match="Wirtschaftsjahr"):
        kopf(datum_bis=date(2027, 1, 31)).pruefe()


def test_zeichensatz_ersatz():
    assert extf._cp1252("Łódź Größe €") == "Lódz Größe €".encode("cp1252")
    assert extf._cp1252("日本") == b"??"


def test_bereinige_belegfeld():
    assert extf.bereinige_belegfeld("RE 2026/001_ä") == "RE2026/001"


def test_document_xml_gegen_xsd(zugferd_pdf, einfaches_pdf):
    belege = [
        belegzip.ZipBeleg("a" * 64, zugferd_pdf, "application/pdf", belegzip.EINGANG, "R-4711 Hosting"),
        belegzip.ZipBeleg("b" * 64, einfaches_pdf, "application/pdf", belegzip.SONSTIGE, "Kontoauszug"),
    ]
    xml, namen = belegzip.document_xml(belege, mandantenname="HENEMM GmbH", beschreibung="Test",
                                       beraternummer=1234567, mandantennummer=12345, erzeugt_am=JETZT)
    schema = etree.XMLSchema(etree.parse(str(XSD)))
    schema.assertValid(etree.fromstring(xml))
    wurzel = etree.fromstring(xml)
    ns = {"d": belegzip.DOC_NS}
    docs = wurzel.findall("d:content/d:document", ns)
    assert [d.get("guid") for d in docs] == [b.guid for b in belege]
    assert docs[0].get("type") == "1" and docs[1].get("type") is None
    assert namen[0].startswith("001_R-4711_Hosting_aaaaaaaa") and namen[0].endswith(".pdf")

    roh = belegzip.baue_zip(belege, mandantenname="HENEMM GmbH", beschreibung="Test")
    with zipfile.ZipFile(io.BytesIO(roh)) as z:
        assert z.namelist() == ["document.xml", *namen]
        assert z.read(namen[0]) == zugferd_pdf


def test_guid_ist_stabil():
    assert belegzip.guid_fuer("a" * 64) == belegzip.guid_fuer("a" * 64)
    assert belegzip.guid_fuer("a" * 64) != belegzip.guid_fuer("b" * 64)
    assert re.fullmatch(r"[0-9A-F-]{36}", belegzip.guid_fuer("a" * 64))


def _liste(tmp_path: Path, belegzeilen: list[str]) -> Path:
    liste = tmp_path / "liste.toml"
    liste.write_text(
        "[paket]\nvon = 2026-12-01\nbis = 2026-12-31\n\n" + "\n".join(belegzeilen), encoding="utf-8"
    )
    return liste


def test_paket_ende_zu_ende(tmp_path, zugferd_pdf, einfaches_pdf):
    (tmp_path / "b").mkdir()
    (tmp_path / "b" / "re.pdf").write_bytes(zugferd_pdf)
    (tmp_path / "b" / "ar.pdf").write_bytes(einfaches_pdf)
    liste = _liste(tmp_path, [
        '[[buchung]]\ndatum = 2026-12-02\nbetrag = "23.80"\nart = "ausgabe"\nkonto = 6815\nbu = "9"\n'
        'belegnummer = "R 4711"\ntext = "Hosting"\nbeleg = "b/re.pdf"\n',
        '[[buchung]]\ndatum = 2026-12-03\nbetrag = "1,50"\nart = "ausgabe"\nkonto = 6855\n'
        'text = "Kontoführung"\n',
        '[[buchung]]\ndatum = 2026-12-15\nbetrag = 5950\nart = "einnahme"\nkonto = 4400\n'
        'belegnummer = "2026-014"\ntext = "AR 2026-014"\nbeleg = "b/ar.pdf"\n',
    ])
    erg = paket.erzeuge(liste, tmp_path / "aus", DatevKonfig(), jetzt=JETZT)
    assert erg.platzhalter == ["Beraternummer", "Mandantennummer", "Bankkonto"]
    namen = sorted(p.relative_to(tmp_path / "aus").as_posix() for p in erg.dateien)
    assert "EXTF_Buchungsstapel_20261201_20261231.csv" in namen
    assert "Belege_Eingang_20261201_20261231.zip" in namen
    assert "Belege_Ausgang_20261201_20261231.zip" in namen
    assert "ohne_Beleglink/EXTF_Buchungsstapel_20261201_20261231_ohne_Beleglink.csv" in namen

    k, _, *buchungen = zeilen((tmp_path / "aus" / namen[namen.index(
        "EXTF_Buchungsstapel_20261201_20261231.csv")]).read_bytes())
    assert k[10:12] == ["1001", "1"]
    assert [(b[0], b[1], b[6], b[7], b[10]) for b in buchungen] == [
        ("23,80", "H", "1800", "6815", "R4711"),
        ("1,50", "H", "1800", "6855", ""),
        ("5950,00", "S", "1800", "4400", "2026-014"),
    ]
    links = [b[19] for b in buchungen]
    assert links[1] == ""

    # Die GUIDs im Stapel stehen genau so in den document.xml der ZIPs
    guids = set()
    for name in ("Belege_Eingang_20261201_20261231.zip", "Belege_Ausgang_20261201_20261231.zip"):
        with zipfile.ZipFile(tmp_path / "aus" / name) as z:
            doc = etree.fromstring(z.read("document.xml"))
            etree.XMLSchema(etree.parse(str(XSD))).assertValid(doc)
            guids |= {d.get("guid") for d in doc.iter(f"{{{belegzip.DOC_NS}}}document")}
    assert {f'BEDI "{g}"' for g in guids} == {links[0], links[2]}

    ohne = zeilen((tmp_path / "aus" / "ohne_Beleglink" /
                   "EXTF_Buchungsstapel_20261201_20261231_ohne_Beleglink.csv").read_bytes())
    assert all(z[19] == "" for z in ohne[2:])
    assert len(list((tmp_path / "aus" / "ohne_Beleglink" / "Belege").iterdir())) == 2

    anleitung = (tmp_path / "aus" / "ANLEITUNG_Steuerberater.txt").read_text(encoding="utf-8")
    assert "PLATZHALTER" in anleitung and "Rechnungseingang" in anleitung
    summen = (tmp_path / "aus" / "Pruefsummen.txt").read_text(encoding="utf-8")
    assert len(summen.strip().splitlines()) == len(erg.dateien) - 1


def test_paket_mit_beleg_aus_archiv(tmp_path, zugferd_pdf):
    archiv = LokalesArchiv(tmp_path / "archiv")
    h = nimm_auf(archiv, zugferd_pdf, dateiname="re.pdf", quelle="datei").eintrag.sha256
    liste = _liste(tmp_path, [
        f'[[buchung]]\ndatum = 2026-12-02\nbetrag = "119.00"\nart = "ausgabe"\nkonto = 6815\n'
        f'bu = "9"\nbelegnummer = "RE-2027-001"\nbeleg_sha256 = "{h}"\n'
    ])
    dk = DatevKonfig(beraternummer=1234567, mandantennummer=12345, bankkonto=1810)
    erg = paket.erzeuge(liste, tmp_path / "aus", dk, archiv, jetzt=JETZT)
    assert erg.platzhalter == [] and erg.anzahl_belege == 1
    z = zeilen((tmp_path / "aus" / "EXTF_Buchungsstapel_20261201_20261231.csv").read_bytes())
    assert z[0][10:12] == ["1234567", "12345"] and z[2][6] == "1810"
    assert z[2][19] == f'BEDI "{belegzip.guid_fuer(h)}"'


@pytest.mark.parametrize("zeile,meldung", [
    ('datum = 2026-12-02\nbetrag = "1"\nart = "kauf"\nkonto = 1', "art"),
    ('datum = 2026-12-02\nbetrag = "-1"\nart = "ausgabe"\nkonto = 1', "positiv"),
    ('datum = 2026-12-02\nart = "ausgabe"\nkonto = 1', "betrag"),
    ('datum = 2026-12-02\nbetrag = "1"\nart = "ausgabe"\nkonto = 1\nbeleg = "fehlt.pdf"', "nicht gefunden"),
])
def test_listenfehler(tmp_path, zeile, meldung):
    liste = _liste(tmp_path, ["[[buchung]]\n" + zeile])
    with pytest.raises(paket.ListenFehler, match=meldung):
        paket.erzeuge(liste, tmp_path / "aus", DatevKonfig())



# --- #23 Quartalspaket aus den Buchungen eines Quartals (Spec docs/specs/datev/quartalspaket.md) ---------------------

GOLDEN = Path(__file__).parent / "golden" / "datev_export"
FESTE_ZEIT = 1799145000.0  # 2027-01-05 10:30 UTC; Zeitstempel der ZIP-Einträge im Golden-Test


def _feste_zipzeit(monkeypatch):
    """`zipfile` liest die Zeit der Einträge aus `time.time`/`time.localtime`; fest gesetzt sind die ZIPs reproduzierbar."""
    monkeypatch.delenv("SOURCE_DATE_EPOCH", raising=False)
    monkeypatch.setattr(zipfile, "time", SimpleNamespace(time=lambda: FESTE_ZEIT,
                                                         localtime=lambda *_: _time.gmtime(FESTE_ZEIT),
                                                         gmtime=_time.gmtime))


def _dateien(ordner: Path) -> list[str]:
    return sorted(p.relative_to(ordner).as_posix() for p in ordner.rglob("*") if p.is_file())


def _zip_inhalt(pfad: Path) -> list[tuple]:
    with zipfile.ZipFile(pfad) as z:
        return [(i.filename, i.date_time, z.read(i.filename)) for i in z.infolist()]


def _golden_erzeugen(ziel: Path, monkeypatch):
    _feste_zipzeit(monkeypatch)
    return paket.erzeuge(GOLDEN / "eingabe" / "liste.toml", ziel, DatevKonfig(), jetzt=JETZT)


def test_ac1_golden_toml_export_unveraendert(tmp_path, monkeypatch):
    """AC-1: Der TOML-Export liefert nach dem Umbau dieselben Dateien wie die Referenz vom Stand vor dem Umbau.

    Die Referenz entsteht einmalig mit `GOLDEN_NEU=1 pytest -k golden` auf dem alten Stand. ZIPs werden Eintrag für
    Eintrag verglichen (Name, Zeit, Inhalt), weil die Deflate-Bytes je zlib-Version abweichen dürfen; aus demselben Grund
    prüft `Pruefsummen.txt` die ZIP-Zeilen gegen die neu erzeugten ZIPs, alle übrigen Zeilen Byte für Byte."""
    erwartet = GOLDEN / "erwartet"
    if os.environ.get("GOLDEN_NEU") == "1":
        shutil.rmtree(erwartet, ignore_errors=True)
        _golden_erzeugen(erwartet, monkeypatch)
    _golden_erzeugen(tmp_path / "aus", monkeypatch)
    ist = tmp_path / "aus"
    assert _dateien(ist) == _dateien(erwartet)
    assert len(_dateien(ist)) >= 10, "Referenz unvollständig"
    for name in _dateien(erwartet):
        if name.endswith(".zip"):
            assert _zip_inhalt(ist / name) == _zip_inhalt(erwartet / name), name
        elif name == "Pruefsummen.txt":
            alt = (erwartet / name).read_text(encoding="utf-8").splitlines()
            neu = (ist / name).read_text(encoding="utf-8").splitlines()
            assert [z.split("  ", 1)[1] for z in neu] == [z.split("  ", 1)[1] for z in alt]
            for a, n in zip(alt, neu):
                datei = n.split("  ", 1)[1]
                if datei.endswith(".zip"):
                    assert n.split("  ")[0] == hashlib.sha256((ist / datei).read_bytes()).hexdigest()
                else:
                    assert n == a, datei
        else:
            assert (ist / name).read_bytes() == (erwartet / name).read_bytes(), name


PDF_EINGANG = b"%PDF-1.4\n% erfunden: Beispielfirma GmbH, Rechnung ERF-101\n%%EOF\n"
PDF_AUSGANG = b"%PDF-1.4\n% erfunden: HENEMM GmbH an Musterkunde, Rechnung AR-2026-031\n%%EOF\n"


def _quelle(daten: bytes) -> paket.ZipBelegQuelle:
    return paket.ZipBelegQuelle(daten, hashlib.sha256(daten).hexdigest(), "application/pdf", "Archiv")


def _posten_mit_personenkonto(personenkonto, konto, bu, betrag, nummer, kreis, daten=None):
    return paket.Posten(datum=date(2026, 11, 4), betrag=Decimal(betrag), art="ausgabe" if kreis == belegzip.EINGANG
                        else "einnahme", konto=konto, bu=bu, belegnummer=nummer, text="Beispielfirma GmbH",
                        belegkreis=kreis, beleg=_quelle(daten) if daten else None, personenkonto=personenkonto)


def _quartalspaket(tmp_path, posten, dk=None, neu=True):
    return paket.erzeuge_aus_posten(posten, von=date(2026, 10, 1), bis=date(2026, 12, 31),
                                    bezeichnung="Quartal 4/2026", ausgabe=tmp_path / "paket",
                                    dk=dk or DatevKonfig(beraternummer=1234567, mandantennummer=12345, bankkonto=1840),
                                    jetzt=JETZT, neu=neu)


def _stapel(ordner: Path) -> list[list[str]]:
    return zeilen((ordner / "EXTF_Buchungsstapel_20261001_20261231.csv").read_bytes())[2:]


def test_ac2_eingangsrechnung_aufwand_an_kreditor(tmp_path):
    """AC-2: Eingangsrechnung: Aufwand 6805 im Soll an Kreditor 70001, Schlüssel 401, Umsatz positiv."""
    _quartalspaket(tmp_path, [_posten_mit_personenkonto(70001, 6805, "401", "119.00", "ERF-101", belegzip.EINGANG,
                                                        PDF_EINGANG)])
    [z] = _stapel(tmp_path / "paket")
    assert (z[0], z[1], z[6], z[7], z[8]) == ("119,00", "S", "6805", "70001", "401")


def test_ac3_ausgangsrechnung_debitor_an_erloes(tmp_path):
    """AC-3: Ausgangsrechnung: Debitor 10011 im Soll an 4400, Schlüssel leer, Beleg im ZIP Rechnungsausgang."""
    _quartalspaket(tmp_path, [_posten_mit_personenkonto(10011, 4400, "", "107.00", "AR-2026-031", belegzip.AUSGANG,
                                                        PDF_AUSGANG)])
    [z] = _stapel(tmp_path / "paket")
    assert (z[0], z[1], z[6], z[7], z[8]) == ("107,00", "S", "10011", "4400", "")
    with zipfile.ZipFile(tmp_path / "paket" / "Belege_Ausgang_20261001_20261231.zip") as zf:
        assert PDF_AUSGANG in [zf.read(n) for n in zf.namelist()]
    assert not (tmp_path / "paket" / "Belege_Eingang_20261001_20261231.zip").exists()


def test_gutschrift_buchungsstapel_umgekehrt(tmp_path):
    """#4 AC-4: Gutschrift desselben Lieferanten: gleiches Gegenkonto und Schlüssel, Aufwand 6805 im Haben, Betrag positiv."""
    rechnung = _posten_mit_personenkonto(70001, 6805, "401", "119.00", "ERF-101", belegzip.EINGANG, PDF_EINGANG)
    gutschrift = _posten_mit_personenkonto(70001, 6805, "401", "50.00", "GS-4711", belegzip.EINGANG)
    gutschrift.gutschrift = True
    _quartalspaket(tmp_path, [rechnung, gutschrift])
    r, g = _stapel(tmp_path / "paket")
    assert (r[0], r[1], r[6], r[7], r[8]) == ("119,00", "S", "6805", "70001", "401")
    assert (g[0], g[1], g[6], g[7], g[8]) == ("50,00", "H", "6805", "70001", "401")


def test_ohne_personenkonto_bleibt_bank_an_gegenkonto(tmp_path):
    """Posten ohne Personenkonto buchen wie bisher über das Bankkonto (TOML-Export)."""
    p = _posten_mit_personenkonto(None, 6815, "9", "23.80", "R4711", belegzip.EINGANG)
    _quartalspaket(tmp_path, [p], neu=False)
    [z] = _stapel(tmp_path / "paket")
    assert (z[1], z[6], z[7]) == ("H", "1840", "6815")


def _archiv_mit(tmp_path, *dokumente) -> tuple[LokalesArchiv, list[str]]:
    archiv = LokalesArchiv(tmp_path / "archiv")
    return archiv, [nimm_auf(archiv, d, dateiname=f"beleg{i}.pdf", quelle="datei").eintrag.sha256
                    for i, d in enumerate(dokumente)]


def _gebucht(sha, personenkonto, gegenkonto, schluessel, betrag, datum, nummer, name):
    """Eine Zeile, wie `buchungen.Speicher.gebuchte` sie in der Liste „gebucht“ liefert."""
    return {"sha256": sha, "personenkonto": personenkonto, "gegenkonto": gegenkonto, "schluessel": schluessel,
            "betrag": betrag, "datum": datum, "rechnungsnummer": nummer, "dateiname": "beleg.pdf", "name": name}


def test_67_beleg_ohne_nummer_bekommt_ersatznummer_aus_dem_datum(tmp_path):
    """#67: Ohne gelesene Rechnungsnummer steht im Belegfeld 1 das Belegdatum als TTMMJJJJ, wie das Steuerbüro es
    einträgt; die Textliste nennt es als Ersatz. Eine gelesene Nummer bleibt unberührt (erfundene Daten)."""
    archiv, (s1, s2) = _archiv_mit(tmp_path, PDF_EINGANG, PDF_AUSGANG)
    ohne = _gebucht(s1, 70001, 6805, "401", 11900, "2026-02-05", None, "Beispielfirma GmbH")
    mit = _gebucht(s2, 10011, 4400, "", 10700, "2026-12-01", "AR-2026-031", "Musterkunde AG")
    posten = paket.posten_aus_buchungen([ohne, mit], archiv)
    p_ohne, p_mit = sorted(posten, key=lambda p: p.personenkonto, reverse=True)
    assert (p_ohne.belegnummer, p_ohne.text) == ("05022026", "Beispielfirma GmbH")
    assert "Ersatz" in p_ohne.notiz and p_mit.notiz == "" and p_mit.belegnummer == "AR-2026-031"
    assert paket.ersatznummer(date(2026, 12, 1)) == "01122026"


def test_posten_aus_buchungen_belegkreis_aus_personenkonto(tmp_path):
    """Belegkreis folgt aus der Kontonummer: 7xxxx Eingang, 1xxxx Ausgang; Beleg aus dem Archiv, Betrag aus Cent."""
    archiv, (s1, s2) = _archiv_mit(tmp_path, PDF_EINGANG, PDF_AUSGANG)
    gebucht = [_gebucht(s1, 70001, 6805, "401", 11900, "2026-11-04", "ERF 101", "Beispielfirma GmbH"),
               _gebucht(s2, 10011, 4400, "", 10700, "2026-12-01", "AR-2026-031", "Musterkunde AG")]
    posten = paket.posten_aus_buchungen(gebucht, archiv)
    p1, p2 = sorted(posten, key=lambda p: p.personenkonto, reverse=True)
    assert (p1.personenkonto, p1.konto, p1.bu, p1.betrag, p1.datum) == (70001, 6805, "401", Decimal("119.00"),
                                                                        date(2026, 11, 4))
    assert p1.belegnummer == "ERF101" and p1.text == "Beispielfirma GmbH" and p1.belegkreis == belegzip.EINGANG
    assert p1.beleg.sha256 == s1 and p1.beleg.daten == PDF_EINGANG
    assert (p2.personenkonto, p2.konto, p2.bu, p2.belegkreis) == (10011, 4400, "", belegzip.AUSGANG)

    _quartalspaket(tmp_path, posten)
    ordner = tmp_path / "paket"
    with zipfile.ZipFile(ordner / "Belege_Eingang_20261001_20261231.zip") as zf:
        assert PDF_EINGANG in [zf.read(n) for n in zf.namelist()]
    with zipfile.ZipFile(ordner / "Belege_Ausgang_20261001_20261231.zip") as zf:
        assert PDF_AUSGANG in [zf.read(n) for n in zf.namelist()]
    stapel = _stapel(ordner)
    assert {(z[6], z[7]) for z in stapel} == {("6805", "70001"), ("10011", "4400")}
    assert all(z[19].startswith("BEDI") for z in stapel)


def test_posten_aus_buchungen_ohne_name_nimmt_rechnungsnummer(tmp_path):
    archiv, (s1,) = _archiv_mit(tmp_path, PDF_EINGANG)
    [p] = paket.posten_aus_buchungen([_gebucht(s1, 70001, 6805, "401", 11900, "2026-11-04", "ERF-101", "")], archiv)
    assert p.text == "ERF-101"


@pytest.mark.parametrize("schaden", ["fehlt", "beschaedigt"])
def test_posten_aus_buchungen_archivfehler(tmp_path, schaden):
    """Fehlt ein Dokument oder passt sein Inhalt nicht zum SHA-256, bricht es mit einer Meldung ab."""
    archiv, (s1,) = _archiv_mit(tmp_path, PDF_EINGANG)
    sha = "e" * 64 if schaden == "fehlt" else s1
    if schaden == "beschaedigt":
        archiv.lese = lambda _schluessel: b"%PDF-1.4 veraendert"
    with pytest.raises(paket.ListenFehler, match=r"nicht im Archiv|beschädigt"):
        paket.posten_aus_buchungen([_gebucht(sha, 70001, 6805, "401", 11900, "2026-11-04", "ERF-101", "X")], archiv)


def test_erzeuge_aus_posten_neu_ueberschreibt_nichts(tmp_path):
    """Mit neu=True führt ein vorhandener Ausgabeordner zum Fehler; nichts darin wird geändert."""
    (tmp_path / "paket").mkdir()
    (tmp_path / "paket" / "alt.txt").write_text("vorher", encoding="utf-8")
    with pytest.raises(FileExistsError):
        _quartalspaket(tmp_path, [_posten_mit_personenkonto(70001, 6805, "401", "119.00", "ERF-101",
                                                            belegzip.EINGANG, PDF_EINGANG)])
    assert _dateien(tmp_path / "paket") == ["alt.txt"]
    assert (tmp_path / "paket" / "alt.txt").read_text(encoding="utf-8") == "vorher"


def test_quartalspaket_anleitung_zahlungen_aus_bankabruf(tmp_path):
    """AC-10 (Teil Paket): keine Zeile mit dem Bankkonto, Anleitung nennt den Bankabruf für Zahlungen."""
    _quartalspaket(tmp_path, [_posten_mit_personenkonto(70001, 6805, "401", "119.00", "ERF-101", belegzip.EINGANG,
                                                        PDF_EINGANG)])
    assert all("1840" not in (z[6], z[7]) for z in _stapel(tmp_path / "paket"))
    anleitung = (tmp_path / "paket" / "ANLEITUNG_Steuerberater.txt").read_text(encoding="utf-8")
    assert re.search(r"Zahlungen[^.]*Bankabruf", anleitung, re.S)



@pytest.mark.parametrize("eingabe,erwartet", [
    ("2026-1", (date(2026, 1, 1), date(2026, 3, 31))),
    ("2026-4", (date(2026, 10, 1), date(2026, 12, 31))),
    ("2026-Q2", (date(2026, 4, 1), date(2026, 6, 30))),
    ("2027-3", (date(2027, 7, 1), date(2027, 9, 30))),
])
def test_quartal_grenzen(eingabe, erwartet):
    from belege.datev import quartal

    assert quartal.grenzen(eingabe) == erwartet


@pytest.mark.parametrize("eingabe", ["2026-5", "2026-0", "2026", "abc", "", "26-4", "2026-Q5"])
def test_quartal_ungueltig(eingabe):
    from belege.datev import quartal

    with pytest.raises(ValueError, match=r"JJJJ-1 bis JJJJ-4.*2026-4"):
        quartal.grenzen(eingabe)


def test_erzeuge_aus_posten_fehler_hinterlaesst_keinen_ordner(tmp_path):
    """Adversary F001: scheitert der Stapel (Betrag 0), entsteht mit neu=True kein Ausgabeordner."""
    with pytest.raises(ValueError, match="positiv"):
        _quartalspaket(tmp_path, [_posten_mit_personenkonto(70001, 6805, "401", "0", "ERF-101", belegzip.EINGANG,
                                                            PDF_EINGANG)])
    assert not (tmp_path / "paket").exists()


def test_quartal_arabisch_indische_ziffern_ungueltig():
    """Adversary F004: nur ASCII-Ziffern gelten als Jahr (arabisch-indische Ziffern für 2026)."""
    from belege.datev import quartal

    jahr = "".join(chr(0x660 + int(c)) for c in "2026")
    with pytest.raises(ValueError, match=r"JJJJ-1 bis JJJJ-4"):
        quartal.grenzen(jahr + "-4")


# ==== #108: Zahlungen ohne Beleg im Paket ===========================================================================

ZAHLUNGEN_OHNE_BELEG = [
    {"finom_id": "Z-1", "datum": "2026-10-15", "betrag": -490, "gegenpartei": "Beispielbank AG",
     "zweck": "Kontoführung Oktober", "grund": "Bankgebühr", "zeitpunkt": "2026-12-22T08:00:00+00:00"},
    {"finom_id": "Z-2", "datum": "2026-12-30", "betrag": 125000, "gegenpartei": "Beispiel Kunde GmbH",
     "zweck": "Erstattung; Überzahlung Rechnung 77", "grund": 'Rückzahlung "ohne Beleg"',
     "zeitpunkt": "2027-01-02T08:00:00+00:00"},
]
KOPF_ZAHLUNGEN = "Datum;Betrag;Gegenpartei;Verwendungszweck;Grund;Hinweis;Festgehalten am"  # #205: Spalte Hinweis


def _paket_nur_zahlungen(tmp_path, zahlungen=ZAHLUNGEN_OHNE_BELEG):
    return paket.erzeuge_aus_posten([], von=date(2026, 10, 1), bis=date(2026, 12, 31), bezeichnung="Quartal 4/2026",
                                    ausgabe=tmp_path / "paket",
                                    dk=DatevKonfig(beraternummer=1234567, mandantennummer=12345, bankkonto=1840),
                                    jetzt=JETZT, neu=True, zahlungen=zahlungen)


def test_108_ac10_zahlungen_ohne_beleg_csv(tmp_path):
    """AC-10: UTF-8 mit BOM, Semikolon, Kopfzeile, deutsche Beträge mit Vorzeichen, TT.MM.JJJJ, CSV-Quoting."""
    _paket_nur_zahlungen(tmp_path)
    roh = (tmp_path / "paket" / "Zahlungen_ohne_Beleg.csv").read_bytes()
    assert roh.startswith(b"\xef\xbb\xbf" + KOPF_ZAHLUNGEN.encode("utf-8"))
    text = roh.decode("utf-8-sig")
    assert '"Erstattung; Überzahlung Rechnung 77"' in text
    kopf, *zeilen = csv.reader(io.StringIO(text, newline=""), delimiter=";")
    assert kopf == KOPF_ZAHLUNGEN.split(";")
    assert [z[:5] for z in zeilen] == [
        ["15.10.2026", "-4,90", "Beispielbank AG", "Kontoführung Oktober", "Bankgebühr"],
        ["30.12.2026", "1.250,00", "Beispiel Kunde GmbH", "Erstattung; Überzahlung Rechnung 77", 'Rückzahlung "ohne Beleg"']]
    assert all(len(z) == 7 and z[5] == "" and z[6] for z in zeilen)


def test_108_ac4_paket_ohne_buchungen_nur_anleitung_liste_und_pruefsummen(tmp_path):
    """AC-4: nur Zahlungen ohne Beleg: kein Stapel, kein ZIP, kein ohne_Beleglink/; die Liste steht in Pruefsummen.txt."""
    erg = _paket_nur_zahlungen(tmp_path, ZAHLUNGEN_OHNE_BELEG[:1])
    ordner = tmp_path / "paket"
    assert _dateien(ordner) == ["ANLEITUNG_Steuerberater.txt", "Pruefsummen.txt", "Zahlungen_ohne_Beleg.csv"]
    assert not (ordner / "ohne_Beleglink").exists()
    assert (erg.anzahl_buchungen, erg.anzahl_belege) == (0, 0)
    summen = dict(reversed(z.split("  ", 1)) for z in (ordner / "Pruefsummen.txt").read_text(encoding="utf-8").splitlines())
    for name in ("ANLEITUNG_Steuerberater.txt", "Zahlungen_ohne_Beleg.csv"):
        assert summen[name] == hashlib.sha256((ordner / name).read_bytes()).hexdigest()
    anleitung = (ordner / "ANLEITUNG_Steuerberater.txt").read_text(encoding="utf-8")
    assert "Zahlungen_ohne_Beleg.csv" in anleitung and "Beispielbank AG" in anleitung


def test_98_ac5_je_teil_eine_buchungszeile_beleg_einmal(tmp_path):
    """#98: Ein Beleg mit Teilen wird zu je einer Zeile je Steuersatz; Beleg, Belegnummer und Konten gleich."""
    archiv, (s1,) = _archiv_mit(tmp_path, PDF_EINGANG)
    z = {**_gebucht(s1, 70001, 6805, "mehrere", 34500, "2026-11-04", "ERF 98", "Beispielfirma GmbH"),
         "teile": [{"schluessel": "402", "betrag": 10700}, {"schluessel": "401", "betrag": 23800}]}
    posten = paket.posten_aus_buchungen([z], archiv)
    assert [(p.bu, p.betrag) for p in posten] == [("402", Decimal("107.00")), ("401", Decimal("238.00"))]
    assert {(p.personenkonto, p.konto, p.belegnummer, p.datum, p.text, p.beleg.sha256) for p in posten} == \
        {(70001, 6805, "ERF98", date(2026, 11, 4), "Beispielfirma GmbH", s1)}

    _quartalspaket(tmp_path, posten)
    ordner = tmp_path / "paket"
    stapel = _stapel(ordner)
    assert sorted((x[0], x[8]) for x in stapel) == [("107,00", "402"), ("238,00", "401")]
    assert {(x[1], x[6], x[7], x[10], x[19]) for x in stapel} == {("S", "6805", "70001", "ERF98", stapel[0][19])}
    assert stapel[0][19].startswith("BEDI")
    assert sum(Decimal(x[0].replace(",", ".")) for x in stapel) == Decimal("345.00")
    with zipfile.ZipFile(ordner / "Belege_Eingang_20261001_20261231.zip") as zf:
        assert [zf.read(n) for n in zf.namelist()].count(PDF_EINGANG) == 1


# ---- #3 Auslieferung 1, AC-6: Teile mit Steuer laut Beleg im Paket --------------------------------------------------

def _mit_teilen_3(s1, teile):
    return {**_gebucht(s1, 70001, 6805, "mehrere", 3925, "2026-11-04", "ERF 3", "Beispielfirma GmbH"), "teile": teile}


def _anleitung_3(tmp_path):
    return (tmp_path / "paket" / "ANLEITUNG_Steuerberater.txt").read_text(encoding="utf-8")


def test_3_ac6_je_teil_ein_posten_summe_ist_belegbrutto(tmp_path):
    archiv, (s1,) = _archiv_mit(tmp_path, PDF_EINGANG)
    teile = [{"schluessel": "402", "betrag": 2140, "steuer": 140}, {"schluessel": "401", "betrag": 1785, "steuer": 285}]
    posten = paket.posten_aus_buchungen([_mit_teilen_3(s1, teile)], archiv)
    assert [(p.bu, p.betrag) for p in posten] == [("402", Decimal("21.40")), ("401", Decimal("17.85"))]
    assert sum(p.betrag for p in posten) == Decimal("39.25")
    assert {(p.personenkonto, p.konto, p.belegnummer, p.beleg.sha256) for p in posten} == {(70001, 6805, "ERF3", s1)}
    _quartalspaket(tmp_path, posten)
    stapel = _stapel(tmp_path / "paket")
    assert sorted((x[0], x[8]) for x in stapel) == [("17,85", "401"), ("21,40", "402")]


def test_3_ac6_abweichende_steuer_steht_als_zusatz_hinter_dem_posten(tmp_path):
    archiv, (s1,) = _archiv_mit(tmp_path, PDF_EINGANG)
    teile = [{"schluessel": "402", "betrag": 2140, "steuer": 141}, {"schluessel": "401", "betrag": 1785, "steuer": 285}]
    posten = paket.posten_aus_buchungen([_mit_teilen_3(s1, teile)], archiv)
    assert [p.notiz for p in posten] == ["Steuer laut Beleg 1,41 € (berechnet 1,40 €)", ""]
    _quartalspaket(tmp_path, posten)
    zeilen_ = _anleitung_3(tmp_path).splitlines()
    i = next(n for n, z in enumerate(zeilen_) if "BU 402" in z)
    assert "Steuer laut Beleg 1,41 € (berechnet 1,40 €)" in zeilen_[i + 1]
    assert "BU 401" in zeilen_[i + 2] and "Steuer laut Beleg" not in zeilen_[i + 2]
    assert _anleitung_3(tmp_path).count("Steuer laut Beleg") == 1


def test_3_ac6_berechnete_steuer_kein_zusatz(tmp_path):
    archiv, (s1,) = _archiv_mit(tmp_path, PDF_EINGANG)
    teile = [{"schluessel": "402", "betrag": 2140, "steuer": 140}, {"schluessel": "401", "betrag": 1785, "steuer": 285}]
    posten = paket.posten_aus_buchungen([_mit_teilen_3(s1, teile)], archiv)
    assert [p.notiz for p in posten] == ["", ""]
    _quartalspaket(tmp_path, posten)
    assert "Steuer laut Beleg" not in _anleitung_3(tmp_path)


def test_3_ac6_teile_ohne_steuer_wie_in_98_kein_zusatz(tmp_path):
    archiv, (s1,) = _archiv_mit(tmp_path, PDF_EINGANG)
    teile = [{"schluessel": "402", "betrag": 10700}, {"schluessel": "401", "betrag": 23800}]
    posten = paket.posten_aus_buchungen([_mit_teilen_3(s1, teile)], archiv)
    assert [p.notiz for p in posten] == ["", ""]


def test_3_ac6_leerer_schluessel_teil_kein_zusatz_bei_steuer_null(tmp_path):
    archiv, (s1,) = _archiv_mit(tmp_path, PDF_EINGANG)
    teile = [{"schluessel": "", "betrag": 2140, "steuer": 0}, {"schluessel": "401", "betrag": 1785, "steuer": 286}]
    posten = paket.posten_aus_buchungen([_mit_teilen_3(s1, teile)], archiv)
    assert [(p.bu, p.notiz) for p in posten] == [("", ""), ("401", "Steuer laut Beleg 2,86 € (berechnet 2,85 €)")]


def test_3_f001_teile_ohne_steuer_nach_euro_umrechnung_kein_zusatz(tmp_path):
    archiv, (s1,) = _archiv_mit(tmp_path, PDF_EINGANG)
    teile = [{"schluessel": "402", "betrag": 1900}, {"schluessel": "401", "betrag": 1600}]  # Steuer entfallen
    posten = paket.posten_aus_buchungen([_mit_teilen_3(s1, teile)], archiv)
    assert [p.notiz for p in posten] == ["", ""]


# ==== #7: Privat (Gesellschafter) im Paket ==========================================================================

PRIVAT = texte_de.GRUND_PRIVAT
PRIVAT_ZAHLUNGEN = [
    {"finom_id": "P-1", "datum": "2026-11-05", "betrag": -4000, "gegenpartei": "Taxi Beispielstadt",
     "zweck": "Fahrt privat", "grund": PRIVAT, "zeitpunkt": "2026-12-22T08:00:00+00:00"},
    {"finom_id": "P-2", "datum": "2026-11-12", "betrag": 4000, "gegenpartei": "Taxi Beispielstadt",
     "zweck": "Erstattung Fahrt", "grund": PRIVAT, "zeitpunkt": "2026-12-22T08:00:00+00:00"},
    {"finom_id": "P-3", "datum": "2026-11-20", "betrag": -490, "gegenpartei": "Beispielbank AG",
     "zweck": "Kontoführung", "grund": "Bankgebühr", "zeitpunkt": "2026-12-22T08:00:00+00:00"},
]
DK_VERR = DatevKonfig(beraternummer=1234567, mandantennummer=12345, bankkonto=1840, verrechnungskonto=1350)


def _privat_paket(tmp_path, posten=(), zahlungen=PRIVAT_ZAHLUNGEN, dk=DK_VERR):
    return paket.erzeuge_aus_posten(list(posten), von=date(2026, 10, 1), bis=date(2026, 12, 31),
                                    bezeichnung="Quartal 4/2026", ausgabe=tmp_path / "paket", dk=dk, jetzt=JETZT,
                                    neu=True, zahlungen=zahlungen)


def test_7_ac2_ac3_private_auszahlung_und_rueckbuchung_gegen_verrechnungskonto(tmp_path):
    _privat_paket(tmp_path)
    a, b = _stapel(tmp_path / "paket")
    assert (a[0], a[1], a[6], a[7], a[8]) == ("40,00", "H", "1840", "1350", "")
    assert a[13] == "Taxi Beispielstadt"
    assert (b[0], b[1], b[6], b[7]) == ("40,00", "S", "1840", "1350")


def test_7_ac4_andere_gruende_bleiben_ohne_posten(tmp_path):
    _privat_paket(tmp_path, zahlungen=[PRIVAT_ZAHLUNGEN[2]])
    assert not list((tmp_path / "paket").glob("EXTF_Buchungsstapel*"))
    assert "Zahlungen_ohne_Beleg.csv" in {p.name for p in (tmp_path / "paket").iterdir()}


def test_49_fehlendes_verrechnungskonto_bricht_ab_statt_1370_einzusetzen(tmp_path):
    dk = DatevKonfig(beraternummer=1234567, mandantennummer=12345, bankkonto=1840)
    with pytest.raises(paket.ListenFehler, match=r"\[datev\] verrechnungskonto fehlt"):
        _privat_paket(tmp_path, dk=dk)
    assert not (tmp_path / "paket").exists(), "kein Paket, auch kein halbes"


def test_7_ac5_ohne_private_zahlung_kein_hinweis(tmp_path):
    dk = DatevKonfig(beraternummer=1234567, mandantennummer=12345, bankkonto=1840)
    erg = _privat_paket(tmp_path, zahlungen=[PRIVAT_ZAHLUNGEN[2]], dk=dk)
    assert "Verrechnungskonto" not in erg.platzhalter


def test_7_ac7_nur_private_zahlungen_sind_quartalspaket_ohne_zips(tmp_path):
    erg = _privat_paket(tmp_path)
    namen = {p.name for p in (tmp_path / "paket").iterdir()}
    assert not [n for n in namen if n.endswith(".zip")] and "ohne_Beleglink" not in namen
    assert erg.anzahl_buchungen == 2 and "Bankkonto" not in erg.platzhalter
    assert "Verrechnungskonto" in (tmp_path / "paket" / "ANLEITUNG_Steuerberater.txt").read_text("utf-8")


def test_7_ac8_belege_und_private_zahlung_bleiben_quartalspaket(tmp_path):
    p = _posten_mit_personenkonto(70001, 6805, "401", "119.00", "ERF-101", belegzip.EINGANG, PDF_EINGANG)
    dk = DatevKonfig(beraternummer=1234567, mandantennummer=12345, verrechnungskonto=1350)
    erg = _privat_paket(tmp_path, [p], zahlungen=PRIVAT_ZAHLUNGEN[:1], dk=dk)
    beleg, privat = _stapel(tmp_path / "paket")
    assert (beleg[1], beleg[6], beleg[7]) == ("S", "6805", "70001")  # Aufwand an Kreditor, nicht über die Bank
    assert (privat[1], privat[6], privat[7]) == ("H", str(paket.PLATZHALTER_BANK), "1350")
    assert "Bankkonto" in erg.platzhalter and len([n for n in (tmp_path / "paket").glob("*.zip")]) == 1


# ---- #8 Auslieferung 1, AC-5: Teile mit je eigenem Gegenkonto im Paket (alle Daten erfunden) ------------------------

def test_8_ac5_je_gegenkonto_teil_eine_buchungszeile_summe_ist_belegbrutto(tmp_path):
    """AC-5: Beleg 119,00 € (BU 401), Teile 80,00 € auf 6815 und 39,00 € auf 6805: je Teil eine Zeile mit eigenem
    Betrag und Gegenkonto des Teils, gleichem BU und Belegfeld; Summe ist das Belegbrutto."""
    archiv, (s1,) = _archiv_mit(tmp_path, PDF_EINGANG)
    z = {**_gebucht(s1, 70001, 6805, "401", 11900, "2026-11-04", "ERF 8", "Beispielfirma GmbH"),
         "teile": [{"schluessel": "401", "betrag": 8000, "steuer": None, "gegenkonto": 6815},
                   {"schluessel": "401", "betrag": 3900, "steuer": None, "gegenkonto": 6805}]}
    posten = paket.posten_aus_buchungen([z], archiv)
    assert [(p.konto, p.bu, p.betrag) for p in posten] == [(6815, "401", Decimal("80.00")),
                                                           (6805, "401", Decimal("39.00"))]
    assert sum(p.betrag for p in posten) == Decimal("119.00")
    assert {(p.personenkonto, p.belegnummer, p.datum, p.beleg.sha256, p.notiz) for p in posten} == \
        {(70001, "ERF8", date(2026, 11, 4), s1, "")}

    _quartalspaket(tmp_path, posten)
    ordner = tmp_path / "paket"
    stapel = _stapel(ordner)
    assert sorted((x[0], x[6]) for x in stapel) == [("39,00", "6805"), ("80,00", "6815")]
    assert {(x[1], x[7], x[8], x[10]) for x in stapel} == {("S", "70001", "401", "ERF8")}
    assert sum(Decimal(x[0].replace(",", ".")) for x in stapel) == Decimal("119.00")
    with zipfile.ZipFile(ordner / "Belege_Eingang_20261001_20261231.zip") as zf:
        assert [zf.read(n) for n in zf.namelist()].count(PDF_EINGANG) == 1


# ==== #140: Kursdifferenz als eigener Posten (Spec docs/specs/fast/kursdifferenz-fremdwaehrung.md), alle Daten erfunden ==

KURSDIFFERENZKONTO = 6889  # erfunden; das echte Konto steht nur in der Server-config.toml


def _usd(sha, kursdifferenz, gutschrift=False, teile=None):
    """Gebuchte Zeile eines USD-Belegs (20,00 USD, EZB-Betrag 18,52 €) mit Kursdifferenz in Cent."""
    z = {**_gebucht(sha, 70002, 6837, "511", 1852, "2026-11-15", "USD-140", "Musterstrom AG"),
         "kursdifferenz": kursdifferenz, "gutschrift": gutschrift}
    if teile:
        z["teile"] = teile
    return z


def test_140_ac6_kursdifferenz_ist_eigener_posten_zum_selben_beleg(tmp_path):
    """AC-6: neben dem Belegposten 18,52 € ein Posten 0,03 € auf dem Kursdifferenzkonto, Gegenkonto Personenkonto,
    gleiche Belegnummer, gleicher Beleg, Datum = Belegdatum, ohne Steuerschlüssel, Text „Kursdifferenz <Lieferant>“."""
    archiv, (s1,) = _archiv_mit(tmp_path, PDF_EINGANG)
    beleg, differenz = paket.posten_aus_buchungen([_usd(s1, 3)], archiv, kursdifferenz=KURSDIFFERENZKONTO)
    assert (beleg.konto, beleg.betrag, beleg.bu) == (6837, Decimal("18.52"), "511")
    assert (differenz.konto, differenz.personenkonto, differenz.betrag, differenz.bu) == \
        (KURSDIFFERENZKONTO, 70002, Decimal("0.03"), "")
    assert (differenz.belegnummer, differenz.datum, differenz.beleg.sha256, differenz.belegkreis) == \
        (beleg.belegnummer, date(2026, 11, 15), s1, belegzip.EINGANG)
    assert differenz.text == "Kursdifferenz Musterstrom AG"


@pytest.mark.parametrize("kursdifferenz, gutschrift, seite", [
    (3, False, "S"),  # Zahlung höher als Beleg-Euro: Verlust, Kursdifferenzkonto im Soll
    (-3, False, "H"),  # Zahlung niedriger: Gewinn im Haben
    (3, True, "H"),  # Gutschrift: umgekehrt
    (-3, True, "S")])
def test_140_ac6_soll_haben_der_kursdifferenz(tmp_path, kursdifferenz, gutschrift, seite):
    archiv, (s1,) = _archiv_mit(tmp_path, PDF_EINGANG)
    posten = paket.posten_aus_buchungen([_usd(s1, kursdifferenz, gutschrift)], archiv, kursdifferenz=KURSDIFFERENZKONTO)
    _quartalspaket(tmp_path, posten)
    beleg, differenz = _stapel(tmp_path / "paket")
    assert (beleg[0], beleg[1], beleg[6], beleg[7]) == ("18,52", "H" if gutschrift else "S", "6837", "70002")
    assert (differenz[0], differenz[1], differenz[6], differenz[7], differenz[8]) == \
        ("0,03", seite, str(KURSDIFFERENZKONTO), "70002", "")
    assert differenz[10] == beleg[10] and differenz[13] == "Kursdifferenz Musterstrom AG"
    assert differenz[19] == beleg[19]  # derselbe Beleglink


@pytest.mark.parametrize("kursdifferenz, seite", [(3, "S"), (-3, "H")])
def test_140_kursdifferenz_bei_kundenrechnung(tmp_path, kursdifferenz, seite):
    """ADR-0021: Ausgangsrechnung in Fremdwährung: Debitor im Soll wie der Beleg, wenn der Kunde mehr zahlt (Gewinn im
    Haben des Kursdifferenzkontos); zahlt er weniger, steht der Debitor im Haben (Verlust im Soll)."""
    archiv, (s1,) = _archiv_mit(tmp_path, PDF_AUSGANG)
    z = {**_gebucht(s1, 10011, 4400, "", 1852, "2026-11-15", "AR-140", "Musterkunde AG"), "kursdifferenz": kursdifferenz}
    _quartalspaket(tmp_path, paket.posten_aus_buchungen([z], archiv, kursdifferenz=KURSDIFFERENZKONTO))
    beleg, differenz = _stapel(tmp_path / "paket")
    assert (beleg[0], beleg[1], beleg[6], beleg[7]) == ("18,52", "S", "10011", "4400")
    assert (differenz[0], differenz[1], differenz[6], differenz[7]) == ("0,03", seite, "10011", str(KURSDIFFERENZKONTO))


def test_140_f003_privat_bezahlt_kursdifferenz_gegen_verrechnungskonto(tmp_path):
    """F003 (ADR-0021): Privat bezahlter Beleg: Die Zahlung lief über das Verrechnungskonto, also bucht auch die
    Kursdifferenz gegen das Verrechnungskonto statt gegen den Kreditor."""
    archiv, (s1,) = _archiv_mit(tmp_path, PDF_EINGANG)
    z = {**_usd(s1, 3), "privat": 1}
    beleg, differenz = paket.posten_aus_buchungen([z], archiv, 1350, kursdifferenz=KURSDIFFERENZKONTO)
    assert (beleg.personenkonto, beleg.privat) == (1350, True)
    assert (differenz.konto, differenz.personenkonto, differenz.privat, differenz.betrag) == \
        (KURSDIFFERENZKONTO, 1350, True, Decimal("0.03"))


def test_140_ac6_kursdifferenz_einmal_je_beleg_auch_mit_teilen(tmp_path):
    """Ein Beleg mit zwei Steuer-Teilen bekommt genau einen Kursdifferenzposten."""
    archiv, (s1,) = _archiv_mit(tmp_path, PDF_EINGANG)
    teile = [{"schluessel": "511", "betrag": 1389}, {"schluessel": "401", "betrag": 463}]
    posten = paket.posten_aus_buchungen([_usd(s1, -48, teile=teile)], archiv, kursdifferenz=KURSDIFFERENZKONTO)
    assert [(p.konto, p.betrag) for p in posten] == [(6837, Decimal("13.89")), (6837, Decimal("4.63")),
                                                    (KURSDIFFERENZKONTO, Decimal("0.48"))]


def test_140_ac6_differenz_null_kein_zusatzposten(tmp_path):
    archiv, (s1,) = _archiv_mit(tmp_path, PDF_EINGANG)
    posten = paket.posten_aus_buchungen([_usd(s1, 0)], archiv, kursdifferenz=KURSDIFFERENZKONTO)
    assert [(p.konto, p.betrag) for p in posten] == [(6837, Decimal("18.52"))]


def test_140_ac7_differenz_ohne_kursdifferenzkonto_bricht_ab(tmp_path):
    """AC-7: Differenz ≠ 0 und kein `[datev] kursdifferenzkonto`: Abbruch mit Meldung, die den Eintrag nennt."""
    archiv, (s1,) = _archiv_mit(tmp_path, PDF_EINGANG)
    with pytest.raises(paket.ListenFehler, match=r"\[datev\] kursdifferenzkonto"):
        paket.posten_aus_buchungen([_usd(s1, 3)], archiv)
    with pytest.raises(paket.ListenFehler, match=r"\[datev\] kursdifferenzkonto"):
        paket.posten_aus_buchungen([_usd(s1, -3)], archiv, kursdifferenz=None)


def test_140_ac7_ac8_ohne_differenz_kein_konto_noetig_alles_wie_bisher(tmp_path):
    """AC-7/AC-8: Differenz 0 oder gar keine Angabe (EUR-Beleg): ohne Konto kein Abbruch, Posten wie bisher."""
    archiv, (s1, s2) = _archiv_mit(tmp_path, PDF_EINGANG, PDF_AUSGANG)
    eur = _gebucht(s2, 70001, 6805, "401", 11900, "2026-11-04", "ERF-101", "Beispielfirma GmbH")
    posten = paket.posten_aus_buchungen([_usd(s1, 0), eur], archiv)
    assert [(p.konto, p.betrag, p.text) for p in posten] == [(6837, Decimal("18.52"), "Musterstrom AG"),
                                                             (6805, Decimal("119.00"), "Beispielfirma GmbH")]
    mit_konto = paket.posten_aus_buchungen([eur], archiv, kursdifferenz=KURSDIFFERENZKONTO)
    assert [(p.konto, p.betrag) for p in mit_konto] == [(6805, Decimal("119.00"))]


# ==== #376 Neue Kreditoren in der Anleitung (Spec docs/specs/datev/neue-kreditoren-im-paket.md), erfundene Daten =======

NEUE_KREDITOREN = """NEUE KREDITOREN
Diese Lieferanten wurden seit der letzten Übergabe in unserem Belegsystem angelegt. Bitte legen Sie
sie vor dem Import des Buchungsstapels als Kreditoren an. Ist eine Nummer bei Ihnen schon vergeben,
bitte nicht überschreiben, sondern uns melden.
  70012  Muster Druck GmbH
  70013  Beispiel Software AG
"""


def _quartalspaket_begleit(tmp_path, begleit):
    paket.erzeuge_aus_posten([_posten_mit_personenkonto(70012, 6805, "401", "119.00", "ERF-101", belegzip.EINGANG,
                                                        PDF_EINGANG)], von=date(2026, 10, 1), bis=date(2026, 12, 31),
                             bezeichnung="Quartal 4/2026", ausgabe=tmp_path / "paket",
                             dk=DatevKonfig(beraternummer=1234567, mandantennummer=12345, bankkonto=1840), jetzt=JETZT,
                             neu=True, begleit=begleit)
    return (tmp_path / "paket" / "ANLEITUNG_Steuerberater.txt").read_text(encoding="utf-8")


def test_376_ac1_anleitung_nennt_neue_kreditoren_vor_dem_stapel(tmp_path):
    """AC-1 (Teil Paket): Abschnitt „NEUE KREDITOREN“ im Wortlaut der Spec, je Lieferant Nummer und Name, vor dem
    Abschnitt zum Stapel."""
    anleitung = _quartalspaket_begleit(tmp_path, paket.Begleit(lieferanten=[(70012, "Muster Druck GmbH"),
                                                                            (70013, "Beispiel Software AG")]))
    assert NEUE_KREDITOREN in anleitung
    assert anleitung.index("NEUE KREDITOREN") < anleitung.index("1. INHALT")


def test_376_ac2_ohne_neue_lieferanten_kein_abschnitt(tmp_path):
    """AC-2/AC-7 (Teil Paket): ohne neue Lieferanten (Vorgabe) fehlt der Abschnitt ganz."""
    assert paket.Begleit().lieferanten == []
    assert "NEUE KREDITOREN" not in _quartalspaket_begleit(tmp_path, paket.Begleit())
