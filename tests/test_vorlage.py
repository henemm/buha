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
    belege.pfad = tmp_path / "z.json"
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



# ==== #163: Relevanzprüfung durch Claude (docs/specs/eingang/unklare-anhaenge-relevanz.md), AC-6 und AC-11 ==========
# `claude -p` ist immer eine Attrappe (conftest.FakeClaude).

def test_relevanz_ac6_zurueckgeholt_wird_nie_wieder_gefragt(umgebung, monkeypatch):
    from conftest import GRUSS_BEGRUENDUNG, FakeClaude, claude_antwort

    from belege import relevanz, vorlage

    claude = FakeClaude(claude_antwort("sicher_irrelevant", GRUSS_BEGRUENDUNG))
    monkeypatch.setattr(relevanz, "rufe", claude)
    h = cli.kern.sha256(SCAN)
    assert umgebung("gmail")[0] == 0  # ohne [relevanz] in config.toml: die Stufe ist an
    e = umgebung.zustand()["anhaenge"][h]
    assert (e["stand"], e["automatisch"], e["modell_grund"]) == (vorlage.WEGLASSEN, True, GRUSS_BEGRUENDUNG)
    assert len(claude.aufrufe) == 1 and umgebung.archiviert() == 1  # nur die erkannte Rechnung

    zustand = umgebung.zustand()  # der Mensch holt den Anhang zurück (Web-App, Konnektor)
    vorlage.zurueck(zustand, h)
    cli.kern.speichere_zustand(umgebung.pfad, zustand)

    assert umgebung("relevanz")[0] == 0
    assert umgebung("gmail")[0] == 0
    assert len(claude.aufrufe) == 1  # keiner der beiden fragt erneut
    e = umgebung.zustand()["anhaenge"][h]
    assert e["stand"] == vorlage.OFFEN and e["relevanz_geprueft"]


def test_relevanz_ac11_automatisch_weggelassen_zurueckholen_marke_bleibt(tmp_path):
    from conftest import GRUSS_BEGRUENDUNG, GRUSS_JPG

    from belege import relevanz, vorlage
    from belege.archiv import LokalesArchiv
    from belege.eingang.gmail import Bericht, Fund

    fund = Fund("m1", "1", "IMG_1.jpg", GRUSS_JPG, "2026-12-24T09:00:00+00:00",
                {"von": "Tante Erna <erna@familie.example>", "betreff": "Weihnachtsgrüße", "datum": None,
                 "message_id": None}, False)
    h = cli.kern.sha256(GRUSS_JPG)
    bericht = Bericht(unklar=[(fund, "Bild, Text nicht lesbar")],
                      relevanz={h: relevanz.Urteil(relevanz.SICHER_IRRELEVANT, GRUSS_BEGRUENDUNG, True)})
    archiv, zustand = LokalesArchiv(tmp_path / "archiv"), {}
    vorlage.aktualisiere(zustand, bericht, archiv)
    e = zustand["anhaenge"][h]
    assert (e["stand"], e["automatisch"], e["modell_grund"]) == (vorlage.WEGLASSEN, True, GRUSS_BEGRUENDUNG)
    assert e["entschieden_am"] and e["relevanz_geprueft"] and e["grund"] == "Bild, Text nicht lesbar"
    assert vorlage.mit_stand(zustand, vorlage.OFFEN) == {} and list(archiv.liste("")) == []

    vorlage.zurueck(zustand, h)
    e = zustand["anhaenge"][h]
    assert e["stand"] == vorlage.OFFEN and "entschieden_am" not in e and e["relevanz_geprueft"]  # die Marke bleibt
    vorlage.aktualisiere(zustand, bericht, archiv)  # dasselbe Urteil noch einmal: der Zurückgeholte bleibt offen
    assert zustand["anhaenge"][h]["stand"] == vorlage.OFFEN


def test_relevanz_f001_von_hand_weggelassen_zurueckgeholt_fragt_nie(umgebung, monkeypatch):
    """Adversary F001: Was der Mensch selbst weggelassen und wieder zurückgeholt hat, beurteilt das Modell nie."""
    from conftest import GRUSS_BEGRUENDUNG, FakeClaude, claude_antwort

    from belege import relevanz, vorlage

    h = cli.kern.sha256(SCAN)
    assert umgebung("gmail")[0] == 0  # Modell nicht erreichbar (conftest): offen, ohne Marke
    assert "relevanz_geprueft" not in umgebung.zustand()["anhaenge"][h]
    assert umgebung("entscheiden", "--weglassen", umgebung.kurz(SCAN))[0] == 0  # der Mensch lässt weg
    zustand = umgebung.zustand()
    vorlage.zurueck(zustand, h)  # und holt zurück (Web-App, Konnektor)
    cli.kern.speichere_zustand(umgebung.pfad, zustand)

    e = umgebung.zustand()["anhaenge"][h]
    assert e["stand"] == vorlage.OFFEN and e["relevanz_geprueft"]
    vorlage.uebernimm(e, relevanz.Urteil(relevanz.SICHER_IRRELEVANT, GRUSS_BEGRUENDUNG, True))
    assert e["stand"] == vorlage.OFFEN and not e.get("automatisch")

    claude = FakeClaude(claude_antwort("sicher_irrelevant", GRUSS_BEGRUENDUNG))
    monkeypatch.setattr(relevanz, "rufe", claude)
    assert umgebung("relevanz")[0] == 0
    assert umgebung("gmail")[0] == 0
    assert claude.aufrufe == []  # keiner der beiden fragt das Modell
    e = umgebung.zustand()["anhaenge"][h]
    assert e["stand"] == vorlage.OFFEN and e["relevanz_geprueft"] and not e.get("automatisch")
