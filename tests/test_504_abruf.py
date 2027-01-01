"""#504: Bank und Postfächer alle 10 Minuten abrufen: ohne Neues sofort fertig und ohne Claude, nie neben einem Lauf."""
import fcntl
import os
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from belege import cli, relevanz, zuordnung
from belege.eingang import finom as finom_modul
from belege.eingang import gmail, kern
from conftest import text_pdf
from test_finom import bewegung, finom, umgebung  # noqa: F401
from test_gmail import FakeGmail, b64, nachricht
from test_imap import firma, foto_mail, pruefe_nur_lesend, rechnung_mail  # noqa: F401
from test_taeglicher_lauf import lauf  # noqa: F401

REPO = Path(__file__).parent.parent
NAME = "Beispiel Software GmbH"


def _rechnung(nummer: str, betrag: str) -> bytes:
    return text_pdf([NAME, "Erfundene Straße 1, 12345 Musterstadt", "Rechnung an Muster GmbH", f"Rechnungsnummer: {nummer}",
                     "Rechnungsdatum: 03.12.2026", f"1 Lizenz {betrag} €", "MwSt 19 %", f"Gesamtbetrag {betrag} €"])


class Gmail(FakeGmail):
    """Zählt zusätzlich, welche Mails geladen wurden."""

    def __init__(self):
        super().__init__({}, {})
        self.geladen = []

    def lege_ab(self, mid: str, daten: bytes, name: str = "rechnung.pdf") -> None:
        self.nachrichten[mid] = nachricht("Ihre Rechnung", [
            {"partId": "1", "filename": name, "mimeType": "application/pdf", "body": {"data": b64(daten)}}],
            ms=str(int(datetime.now(timezone.utc).timestamp() * 1000)))

    def get(self, userId, id, format=None, messageId=None):
        self.geladen.append(id)
        return super().get(userId, id, format, messageId)


class Takt:
    def __init__(self, firma, monkeypatch):  # noqa: F811
        self.firma, self.gmail, self.bewegungen, self.bank_fehler = firma, Gmail(), [], None
        self.bankabrufe, self.zugeordnet = 0, 0
        (firma.ordner / "token.json").write_text("{}", encoding="utf-8")
        firma.config_pfad.write_text(firma.config_pfad.read_text(encoding="utf-8")
                                     + '[gmail]\ntoken = "token.json"\nsuche = "has:attachment"\n', encoding="utf-8")
        self.gmail_fehler = None

        def verbinde(*_a, browser=True):
            assert not browser
            if self.gmail_fehler:
                raise self.gmail_fehler
            return self.gmail

        async def hole(*_a):
            self.bankabrufe += 1
            if self.bank_fehler:
                raise self.bank_fehler
            return self.bewegungen

        echt = zuordnung.Speicher.speichere

        def speichere(selbst, *a, **kw):
            self.zugeordnet += 1
            return echt(selbst, *a, **kw)

        monkeypatch.delenv("BELEGE_SPERRE_GEHALTEN", raising=False)
        monkeypatch.setattr(gmail, "verbinde", verbinde)
        monkeypatch.setattr(finom_modul, "hole_bewegungen", hole)
        monkeypatch.setattr(zuordnung.Speicher, "speichere", speichere)

    def __call__(self):
        self.gmail.geladen, self.firma.server.befehle, self.bankabrufe, self.zugeordnet = [], [], 0, 0
        return self.firma.belege("abruf")

    def mails_geladen(self) -> bool:
        return bool(self.gmail.geladen) or any("FETCH" in b for b in self.firma.server.befehle)

    def paare(self) -> list:
        return zuordnung.Speicher(self.firma.k.zustand_pfad.parent / "bewegungen.sqlite").lese()[1]


@pytest.fixture
def takt(firma, monkeypatch) -> Takt:  # noqa: F811
    return Takt(firma, monkeypatch)


def test_neue_rechnung_und_zahlung_werden_ohne_zutun_zugeordnet(takt):
    takt.bewegungen = [bewegung(1, "2026-12-04T09:00:00", betrag=119.0) | {"participantName": NAME}]
    takt.gmail.lege_ab("m1", _rechnung("ERF-1", "119,00"))
    rc, aus, _ = takt()
    assert rc == 0, aus
    assert len(takt.firma.index()) == 1 and len(takt.paare()) == 1


def test_ohne_neues_wird_keine_mail_geladen_und_nicht_zugeordnet(takt):
    takt.gmail.lege_ab("m1", _rechnung("ERF-1", "119,00"))
    takt.firma.server.lege_ab("INBOX", rechnung_mail(), eingang=datetime.now(timezone.utc))
    assert takt()[0] == 0 and takt.mails_geladen() and takt.zugeordnet
    pruefe_nur_lesend(takt.firma.server)
    rc, aus, _ = takt()
    assert rc == 0 and not takt.mails_geladen() and not takt.zugeordnet and takt.bankabrufe == 1
    assert aus.splitlines()[-1].count("nichts Neues") == 3
    assert not any(b.startswith("SELECT") for b in takt.firma.server.befehle)
    takt.gmail.lege_ab("m2", _rechnung("ERF-2", "42,00"))
    assert takt()[0] == 0 and "m2" in takt.gmail.geladen and takt.zugeordnet
    assert len(takt.firma.index()) == 3


def test_mail_waehrend_des_abrufs_bleibt_fuer_den_naechsten_neu(takt, monkeypatch):
    takt.gmail.lege_ab("m1", _rechnung("ERF-1", "119,00"))
    echt = cli.cmd_gmail

    def hole_und_empfange(args, k):
        rc = echt(args, k)
        takt.gmail.lege_ab("m2", _rechnung("ERF-2", "42,00"))
        return rc
    with monkeypatch.context() as m:
        m.setattr(cli, "cmd_gmail", hole_und_empfange)
        assert takt()[0] == 0 and len(takt.firma.index()) == 1
    assert takt()[0] == 0 and len(takt.firma.index()) == 2


def test_neue_zahlung_allein_loest_die_zuordnung_aus(takt):
    takt.gmail.lege_ab("m1", _rechnung("ERF-1", "119,00"))
    assert takt()[0] == 0 and not takt.paare()
    takt.bewegungen = [bewegung(1, "2026-12-04T09:00:00", betrag=119.0) | {"participantName": NAME}]
    assert takt()[0] == 0 and not takt.mails_geladen() and len(takt.paare()) == 1


def _foto(takt, betreff="Fotos vom Termin", daten=b"\xff\xd8\xff" + b"erfunden" * 4000):
    takt.firma.server.lege_ab("INBOX", foto_mail(betreff, daten=daten), eingang=datetime.now(timezone.utc))


def test_neuer_unklarer_anhang_wird_im_selben_takt_beurteilt_und_nur_er(takt):  # #508
    _foto(takt)
    assert takt()[0] == 0 and len(takt.firma.claude.aufrufe) == 1
    [eintrag] = takt.firma.zustand()["anhaenge"].values()
    assert eintrag.get("relevanz_geprueft")
    assert takt()[0] == 0 and len(takt.firma.claude.aufrufe) == 1  # nichts Neues: Claude nicht gefragt
    takt.gmail.lege_ab("m1", _rechnung("ERF-1", "119,00"))
    assert takt()[0] == 0 and len(takt.firma.claude.aufrufe) == 1  # Neues, aber nichts Unklares


def test_modellfehler_laesst_den_abruf_gelingen_und_wird_nicht_je_takt_wiederholt(takt, monkeypatch):  # #508
    aufrufe = []

    def kaputt(*_a, **_kw):
        aufrufe.append(1)
        raise OSError("geheimer Text")
    with monkeypatch.context() as m:
        m.setattr(relevanz, "rufe", kaputt)
        _foto(takt)
        rc, aus, err = takt()
        assert rc == 0 and len(aufrufe) == 1 and "geheimer Text" not in aus + err
        takt.gmail.lege_ab("m1", _rechnung("ERF-1", "119,00"))
        assert takt()[0] == 0 and len(aufrufe) == 1
    assert takt.firma.belege("relevanz", "--ohne-browser")[0] == 0  # der tägliche Lauf holt es nach
    [eintrag] = [a for a in takt.firma.zustand()["anhaenge"].values() if a["stand"] != "archiviert"]
    assert eintrag.get("relevanz_geprueft")


def test_scheitert_die_pruefung_selbst_bleibt_der_abruf_erfolgreich(takt, monkeypatch):  # #508
    def bumm(*_a):
        raise RuntimeError("geheimer Text")
    monkeypatch.setattr(cli, "cmd_relevanz", bumm)
    _foto(takt)
    rc, aus, err = takt()
    assert rc == 0 and "geheimer Text" not in aus + err and "RuntimeError" in err


def test_ohne_zeit_wird_nichts_mehr_begonnen(takt):  # #508: der Abruf darf höchstens 9 Minuten dauern
    takt.firma.config_pfad.write_text(takt.firma.config_pfad.read_text(encoding="utf-8")
                                      + "[relevanz]\nzeitgrenze = 600\n", encoding="utf-8")
    _foto(takt)
    assert takt()[0] == 0 and not takt.firma.claude.aufrufe


@pytest.mark.parametrize("quelle", ["bank", "imap", "gmail"])
def test_eine_gescheiterte_quelle_haelt_die_anderen_nicht_auf(takt, quelle):
    takt.gmail.lege_ab("m1", _rechnung("ERF-1", "119,00"))
    takt.firma.server.lege_ab("INBOX", rechnung_mail(), eingang=datetime.now(timezone.utc))
    fehler = OSError("geheimer Text")
    if quelle == "bank":
        takt.bank_fehler = fehler
    elif quelle == "gmail":
        takt.gmail_fehler = fehler
    else:
        takt.firma.server.fehler_fetch = fehler
    rc, aus, err = takt()
    assert rc == 1 and "gescheitert" in aus and "geheimer Text" not in aus + err
    assert len(takt.firma.index()) == (2 if quelle == "bank" else 1) and takt.zugeordnet
    takt.bank_fehler = takt.gmail_fehler = takt.firma.server.fehler_fetch = None
    assert takt()[0] == 0 and len(takt.firma.index()) == 2  # nichts übersprungen


def test_gescheiterte_zuordnung_wird_wiederholt(takt, monkeypatch):
    takt.gmail.lege_ab("m1", _rechnung("ERF-1", "119,00"))
    with monkeypatch.context() as m:
        m.setattr(cli, "cmd_kontieren", lambda *_: 1)
        assert takt()[0] == 1
    assert takt()[0] == 0 and takt.zugeordnet
    assert takt()[0] == 0 and not takt.zugeordnet


def test_bank_pausiert_bei_zu_vielen_anfragen_ohne_fehler(takt, monkeypatch):
    takt.bank_fehler = finom_modul.ZuOft("Finom-MCP initialize: 429")
    rc, aus, _ = takt()
    assert rc == 5 and "eine Stunde Pause" in aus
    takt.bank_fehler = None
    assert takt()[0] == 5 and takt.bankabrufe == 0
    assert takt.firma.belege("finom")[0] == 0 and takt.bankabrufe == 1  # der tägliche Lauf fragt trotzdem
    spaeter = (datetime.now(timezone.utc) + timedelta(minutes=61)).isoformat(timespec="seconds")
    monkeypatch.setattr(kern, "jetzt_utc", lambda: spaeter)
    assert takt()[0] == 0 and takt.bankabrufe == 1


async def test_finom_429_ist_ein_eigener_ausgang(finom, umgebung):  # noqa: F811
    umgebung.verbunden()
    finom.mcp_status = 429
    rc, _, err = await umgebung.belege()
    assert rc == 5 and "429" in err and "GEHEIM" not in err
    finom.mcp_status = None
    umgebung.verbunden(ablauf_in=-10)
    finom.token_status = 429
    vorher = umgebung.zugang_roh()
    assert (await umgebung.belege())[0] == 5 and umgebung.zugang_roh() == vorher


def test_ohne_gmail_anmeldung_wartet_nichts_auf_einen_browser(takt):
    (takt.firma.ordner / "token.json").unlink()
    rc, aus, _ = takt()
    assert rc == 1 and "Gmail: gescheitert" in aus and "Firmenpostfach: nichts Neues" in aus


def test_buhas_entscheidungen_bleiben_neben_dem_gemerkten_stand(takt):
    takt.firma.setze_zustand({"eigenes": 1, "anhaenge": {}})
    takt.gmail.lege_ab("m1", _rechnung("ERF-1", "119,00"))
    assert takt()[0] == 0
    zustand = takt.firma.zustand()
    assert zustand["eigenes"] == 1 and zustand["abruf"]["gmail"] == ["m1"] and zustand["gmail_letzter_lauf"]


# ---- Skripte -----------------------------------------------------------------------------------------------------

@pytest.fixture
def skript(tmp_path):
    (tmp_path / "daten").mkdir()
    bin_, protokoll = tmp_path / "bin", tmp_path / "aufrufe"
    bin_.mkdir()
    # flock wie util-linux, auf Rechnern ohne dieses Programm: sperrt den geerbten Dateideskriptor
    (bin_ / "flock").write_text("#!/usr/bin/env python3\nimport fcntl, sys\ntry:\n    fcntl.flock(int(sys.argv[-1]), "
                                "fcntl.LOCK_EX | fcntl.LOCK_NB)\nexcept BlockingIOError:\n    sys.exit(1)\n")
    (bin_ / "timeout").write_text('#!/bin/bash\nshift 3\nexec "$@"\n')
    (bin_ / "belege").write_text(f'#!/bin/bash\necho "$* $BELEGE_SPERRE_GEHALTEN" >> "{protokoll}"\nexit "${{CODE:-0}}"\n')
    for p in bin_.iterdir():
        p.chmod(0o755)

    def starte(**umgebung_):
        protokoll.write_text("")
        env = {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "HOME": str(tmp_path), "BELEGE_ORDNER": str(tmp_path),
               "BELEGE_BEFEHL": str(bin_ / "belege"), "BELEGE_ABRUF_STEMPEL": str(tmp_path / "stempel"), **umgebung_}
        erg = subprocess.run([str(REPO / "scripts" / "haeufiger-lauf.sh")], env=env, capture_output=True, text=True)
        return erg.returncode, erg.stdout + erg.stderr, protokoll.read_text(), (tmp_path / "stempel").exists()
    return starte


def test_skript_stempelt_nur_nach_erfolg(skript):
    assert skript(CODE="1")[0] == 1 and not skript(CODE="1")[3]
    assert skript(CODE="5") == (0, "", "abruf 1\n", False)  # Bank pausiert
    assert skript() == (0, "", "abruf 1\n", True)


def test_skript_endet_still_solange_ein_lauf_laeuft(skript, tmp_path):
    with open(tmp_path / "daten" / "lauf.lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        assert skript() == (0, "", "", False)


def test_taeglicher_lauf_wartet_auf_einen_abruf(lauf, tmp_path):  # noqa: F811
    (tmp_path / "bin" / "flock").write_text('#!/bin/bash\n[ "$1 $2" = "-w 600" ]\n')
    assert lauf()[0] == 0
