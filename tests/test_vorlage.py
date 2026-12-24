"""Merkliste über die Befehlszeile: vorlegen, erinnern, entscheiden."""

import json

import pytest

from belege import cli, erkennung
from test_gmail import FakeGmail, b64, nachricht

SCAN, RECHNUNG, SCAN2 = b"%PDF-1.7 S", b"%PDF-1.7 R", b"%PDF-1.7 T"
TEXTE = {SCAN: "", SCAN2: "", RECHNUNG: "Lieferant AG Musterweg 1, 12345 Musterstadt Rechnungsnummer: 4711 Summe 119,00 €"}


def mail(name, daten):
    return nachricht(name, [{"partId": "1", "mimeType": "application/pdf", "filename": name,
                             "body": {"data": b64(daten)}}])


@pytest.fixture
def umgebung(tmp_path, monkeypatch, capsys):
    (tmp_path / "config.toml").write_text(
        '[archiv]\ntyp = "lokal"\npfad = "archiv"\n[index]\npfad = "m.jsonl"\nzustand = "z.json"\n', encoding="utf-8")
    service = FakeGmail({"m1": mail("scan.pdf", SCAN), "m2": mail("re.pdf", RECHNUNG)}, {})
    monkeypatch.setattr(cli.gmail, "verbinde", lambda *a, **k: service)
    monkeypatch.setattr(erkennung, "pdf_text", TEXTE.__getitem__)

    def belege(*args):
        rc = cli.main(["--config", str(tmp_path / "config.toml"), *args])
        return rc, capsys.readouterr()

    belege.service = service
    belege.zustand = lambda: json.loads((tmp_path / "z.json").read_text(encoding="utf-8"))
    belege.archiviert = lambda: len(list((tmp_path / "archiv").glob("dokumente/*")))
    belege.kurz = lambda daten: cli.kern.sha256(daten)[:12]
    return belege


def test_offene_erscheinen_auch_ohne_erneuten_fund(umgebung):
    umgebung("gmail")
    umgebung.service.nachrichten.clear()
    _, aus = umgebung("gmail")
    assert "1 Anhänge offen" in aus.out and umgebung.kurz(SCAN) in aus.out and "scan.pdf" in aus.out


def test_weglassen_gilt_auch_fuer_erkannte_belege(umgebung):
    _, aus = umgebung("gmail", "--trocken")
    assert "1 Anhänge würden archiviert" in aus.out and "gmail_letzter_lauf" not in umgebung.zustand()
    rc, aus = umgebung("entscheiden", "--weglassen", umgebung.kurz(SCAN), umgebung.kurz(RECHNUNG))
    assert rc == 0 and "offen" not in aus.out
    _, aus = umgebung("gmail")
    assert "0 neu archiviert" in aus.out and "offen" not in aus.out and umgebung.archiviert() == 0
    # Umkehrbar, solange die Mail da ist
    assert umgebung("entscheiden", "--nimm", umgebung.kurz(RECHNUNG))[0] == 0
    assert umgebung.archiviert() == 1


def test_nimm_archiviert_und_schliesst_ab(umgebung):
    umgebung("gmail")
    rc, aus = umgebung("entscheiden", "--nimm", umgebung.kurz(SCAN))
    assert rc == 0 and "scan.pdf" in aus.out and umgebung.archiviert() == 2
    assert umgebung.zustand()["anhaenge"] == {}


def test_nimm_ohne_mail_bleibt_offen(umgebung):
    umgebung("gmail")
    umgebung.service.nachrichten["m1"] = mail("anders.pdf", SCAN2)
    rc, aus = umgebung("entscheiden", "--nimm", umgebung.kurz(SCAN))
    assert rc == 1 and "nicht mehr gefunden" in aus.err and "1 Anhänge offen" in aus.out


@pytest.mark.parametrize("args", [
    ["--weglassen", "abc"], ["--weglassen", "ffffffffffff"],
    ["--weglassen", "{scan}", "--nimm", "{scan}"], ["--weglassen", "{scan}", "ffffffffffff"],
])
def test_fehleingabe_aendert_nichts(umgebung, args):
    umgebung("gmail")
    vorher = umgebung.zustand()
    rc, aus = umgebung("entscheiden", *[a.format(scan=umgebung.kurz(SCAN)) for a in args])
    assert rc == 2 and "Nichts geändert" in aus.err and umgebung.zustand() == vorher


def test_probelauf_eintrag_verschwindet_nach_echtem_lauf(umgebung):
    umgebung("gmail", "--trocken")
    umgebung("gmail")
    assert [a["dateiname"] for a in umgebung.zustand()["anhaenge"].values()] == ["scan.pdf"]


def test_neue_regel_raeumt_offene_auf(umgebung, monkeypatch):
    umgebung("gmail")
    monkeypatch.setitem(TEXTE, SCAN, "Ein lesbarer Brief ohne jedes Merkmal, das für die Buchhaltung zählt.")
    umgebung("gmail")
    assert umgebung.zustand()["anhaenge"] == {}


def test_13_zurueck_hebt_weglassen_auf():
    from belege import vorlage

    zustand = {"anhaenge": {"a" * 64: {"stand": vorlage.OFFEN, "grund": "Scan ohne lesbaren Text", "dateiname": "scan.pdf",
                                       "datum": "2026-12-18", "von": None, "betreff": "Scan", "mail_id": "m1", "teil_id": "1"}}}
    vorlage.lasse_weg(zustand, "a" * 64)
    assert "entschieden_am" in zustand["anhaenge"]["a" * 64]
    vorlage.zurueck(zustand, "a" * 64)
    eintrag = zustand["anhaenge"]["a" * 64]
    assert eintrag["stand"] == vorlage.OFFEN and "entschieden_am" not in eintrag
    assert vorlage.mit_stand(zustand, vorlage.OFFEN) == {"a" * 64: eintrag}
