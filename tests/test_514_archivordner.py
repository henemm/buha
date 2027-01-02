"""#514: Mails im Archivordner des Firmenpostfachs zählen wie die im Posteingang, auch wenn sie dazwischen verschoben werden."""
import tomllib
from datetime import timedelta
from pathlib import Path

import pytest

from belege import cli, config
from belege.eingang import imap
from conftest import GRUSS_JPG
from test_504_abruf import Takt
from test_gmail import FakeGmail
from test_imap import (ALT, BELEG_TEXT, EINGANG, PASSWORT, RECHNUNG2_PDF, RECHNUNG_PDF, UV_ARCHIV, VON_SHOP,  # noqa: F401
                       _offen_rechnung, firma, foto_mail, mail, pruefe_nur_lesend, rechnung_mail, sha)

ORDNER = ["INBOX", "Archive"]


@pytest.fixture
def archiv(firma, monkeypatch):  # noqa: F811
    """Firmenpostfach mit Posteingang und Archivordner; es gab schon einen Lauf."""
    firma.konfig(ordner=ORDNER)
    firma.server.ordner["Archive"] = [UV_ARCHIV, {}]
    firma.setze_zustand({"imap_letzter_lauf": ALT})
    monkeypatch.setattr(cli.gmail, "verbinde", lambda *a, **k: FakeGmail({}, {}))
    return firma


@pytest.fixture
def takt(archiv, monkeypatch):
    return Takt(archiv, monkeypatch)


def _im_fenster(firma):  # noqa: F811
    """Die erfundenen Mails liegen weiter im Suchfenster des nächsten Laufs."""
    firma.setze_zustand({**firma.zustand(), "imap_letzter_lauf": ALT})


# ---- vor dem ersten Abruf archiviert ----

def test_taeglicher_lauf_liest_archivierte_mail(archiv):
    uid = archiv.server.lege_ab("Archive", rechnung_mail())
    rc, _, err = archiv.belege("imap")
    assert rc == 0, err
    assert [(e.sha256, e.quell_id) for e in archiv.index()] == [(sha(RECHNUNG_PDF), f"imap:Archive:{UV_ARCHIV}:{uid}/2")]
    pruefe_nur_lesend(archiv.server)


def test_haeufiger_abruf_liest_archivierte_mail(takt):
    takt.firma.server.lege_ab("Archive", rechnung_mail())
    _, aus, err = takt()
    assert "Firmenpostfach: verarbeitet" in aus, err
    assert [e.sha256 for e in takt.firma.index()] == [sha(RECHNUNG_PDF)]
    pruefe_nur_lesend(takt.firma.server)


def test_alter_bestand_des_archivordners_bleibt_ungelesen(archiv):
    archiv.server.lege_ab("Archive", rechnung_mail(), EINGANG - timedelta(days=30))
    archiv.server.lege_ab("Archive", rechnung_mail("Neu", RECHNUNG2_PDF))
    assert archiv.belege("imap")[0] == 0
    assert [e.sha256 for e in archiv.index()] == [sha(RECHNUNG2_PDF)]
    assert not [b for b in archiv.server.befehle if b.startswith("UID FETCH 1 ")]


# ---- nach dem Abruf verschoben: nichts doppelt ----

def test_verschobener_beleg_kommt_nicht_doppelt(takt):
    s = takt.firma.server
    uid = s.lege_ab("INBOX", rechnung_mail())
    takt()
    s.verschiebe(uid)
    _im_fenster(takt.firma)
    _, aus, err = takt()
    assert "Firmenpostfach: verarbeitet" in aus, err
    assert len(takt.firma.index()) == 1 and takt.firma.zustand().get("anhaenge", {}) == {}


def test_verschobener_offener_anhang_einmal_offen_und_einmal_beurteilt(takt):
    firma_, s = takt.firma, takt.firma.server
    uid = s.lege_ab("INBOX", foto_mail())
    takt()
    assert len(firma_.claude.aufrufe) == 1
    neu = s.verschiebe(uid)
    _im_fenster(firma_)
    takt()
    _im_fenster(firma_)
    assert firma_.belege("imap")[0] == 0  # täglicher Lauf
    (h, eintrag), = firma_.zustand()["anhaenge"].items()
    assert h == sha(GRUSS_JPG) and eintrag["stand"] == "offen"
    assert eintrag["mail_id"] == f"imap:Archive:{UV_ARCHIV}:{neu}"  # der neue Ort, ohne Suche erreichbar
    assert len(firma_.claude.aufrufe) == 1


@pytest.mark.parametrize("ort", [{"mail_id": "hochgeladen:abc", "teil_id": "hochgeladen"}, {"mail_id": "gmail-1", "teil_id": "2"}])
def test_eintrag_anderer_herkunft_behaelt_seinen_ort(archiv, ort):
    """Dieselbe Datei hochgeladen oder über Gmail vorgemerkt und am selben Tag im Firmenpostfach."""
    archiv.server.lege_ab("INBOX", foto_mail())
    assert archiv.belege("imap")[0] == 0
    zustand = archiv.zustand()
    zustand["anhaenge"][sha(GRUSS_JPG)].update(ort)
    archiv.setze_zustand({**zustand, "imap_letzter_lauf": ALT})
    assert archiv.belege("imap")[0] == 0
    eintrag = archiv.zustand()["anhaenge"][sha(GRUSS_JPG)]
    assert {s: eintrag[s] for s in ort} == ort


def test_weggelassenes_bleibt_nach_dem_verschieben_weg(takt):
    firma_, s = takt.firma, takt.firma.server
    uid = s.lege_ab("INBOX", foto_mail())
    takt()
    assert firma_.belege("entscheiden", "--weglassen", sha(GRUSS_JPG)[:12])[0] == 0
    vorher = firma_.zustand()["anhaenge"]
    s.verschiebe(uid)
    _im_fenster(firma_)
    takt()
    assert firma_.zustand()["anhaenge"] == vorher


def test_mail_ohne_anhang_nach_dem_verschieben_nicht_doppelt(takt):
    def anzahl():
        return len(takt.firma.index()), len(takt.firma.zustand().get("anhaenge", {}))

    s = takt.firma.server
    uid = s.lege_ab("INBOX", mail("Ihre Rechnung Nr. 12345", BELEG_TEXT, von=VON_SHOP))
    takt()
    vorher = anzahl()
    assert sum(vorher) == 1
    s.verschiebe(uid)
    _im_fenster(takt.firma)
    takt()
    assert anzahl() == vorher


def test_waehrend_des_abrufs_verschoben_zaehlt_die_mail_einmal(archiv, monkeypatch):
    s, echt = archiv.server, imap._lies
    s.lege_ab("INBOX", rechnung_mail())

    def lies(conn, kennung, uid):
        gelesen = echt(conn, kennung, uid)
        if kennung.startswith("imap:INBOX:"):
            s.verschiebe(int(uid))  # gleich nach dem Lesen, bevor der Archivordner an der Reihe ist
        return gelesen
    monkeypatch.setattr(imap, "_lies", lies)
    berichte, importiere = [], imap.importiere
    monkeypatch.setattr(imap, "importiere", lambda *a, **kw: berichte.append(importiere(*a, **kw)) or berichte[-1])
    rc, _, err = archiv.belege("imap")
    assert rc == 0, err
    assert len(archiv.index()) == 1
    assert (berichte[0].mails, len(berichte[0].neu), berichte[0].doppelt) == (1, 1, [])


# ---- vorgemerkter Anhang nach dem Verschieben ----

def test_entscheiden_nimm_findet_den_verschobenen_anhang(archiv):
    h = _offen_rechnung(archiv)
    archiv.server.lege_ab("Archive", rechnung_mail("Andere", RECHNUNG2_PDF))
    neu = archiv.server.verschiebe(1)
    rc, _, err = archiv.belege("entscheiden", "--nimm", h[:12])
    assert rc == 0, err
    (e,) = archiv.index()
    assert (e.sha256, e.quell_id) == (h, f"imap:Archive:{UV_ARCHIV}:{neu}/2") and archiv.zustand()["anhaenge"] == {}
    pruefe_nur_lesend(archiv.server)


def test_suche_nur_in_eingestellten_ordnern_und_um_den_eingangstag(archiv):
    h = _offen_rechnung(archiv)
    archiv.server.verschiebe(1, nach="Papierkorb")
    archiv.server.lege_ab("Archive", rechnung_mail("Alt", RECHNUNG2_PDF), EINGANG - timedelta(days=30), uid=7)
    rc, _, err = archiv.belege("entscheiden", "--nimm", h[:12])
    assert rc == 1 and "im Postfach nicht mehr gefunden" in err
    assert archiv.server.geoeffnet() == set(ORDNER)
    assert not [b for b in archiv.server.befehle if b.startswith("UID FETCH 7 ")]
    assert archiv.zustand()["anhaenge"][h]["stand"] == "offen"


def test_messen_findet_verschobene_belege(archiv):
    uid = archiv.server.lege_ab("INBOX", rechnung_mail())
    archiv.belege("imap")
    archiv.server.verschiebe(uid)
    _, out, err = archiv.belege("relevanz", "--messen", "--ohne-browser")
    assert "1 vorgelegt" in out and "· 0 im Postfach nicht mehr gefunden" in out.splitlines()[0], err


# ---- fehlender Ordner ----

def test_fehlender_archivordner_haelt_den_posteingang_nicht_auf(takt, caplog):
    del takt.firma.server.ordner["Archive"]
    takt.firma.server.lege_ab("INBOX", rechnung_mail())
    for _ in range(2):  # auch wenn beim zweiten Mal nichts Neues da ist: gelesen wird, aber es gilt nicht als Erfolg
        rc, aus, err = takt()
        assert rc == 1 and "Firmenpostfach: gescheitert" in aus
        assert "Ordner Archive im Firmenpostfach nicht gefunden; die übrigen sind gelesen" in err
        assert len(takt.firma.index()) == 1
        assert takt.firma.zustand()["imap_letzter_lauf"] == ALT  # das Suchfenster wartet auf den Ordner
    takt.firma.server.ordner["Archive"] = [UV_ARCHIV, {}]
    takt.firma.server.lege_ab("Archive", rechnung_mail("Neu", RECHNUNG2_PDF))
    rc, aus, err = takt()
    assert "Firmenpostfach: verarbeitet" in aus, err
    assert len(takt.firma.index()) == 2 and takt.firma.zustand()["imap_letzter_lauf"] > ALT
    assert "Ordner Archive im Firmenpostfach nicht gefunden" in caplog.text and PASSWORT not in caplog.text


def test_fehlender_erster_ordner_bleibt_ein_fehler(archiv):
    del archiv.server.ordner["INBOX"]
    rc, _, err = archiv.belege("imap")
    assert rc == 1 and "Ordner INBOX im Firmenpostfach nicht gefunden" in err
    assert archiv.zustand() == {"imap_letzter_lauf": ALT}


# ---- Gmail-Weg ----

def test_gmail_suche_schliesst_archivierte_mails_nicht_aus():
    """In Gmail heißt Archivieren: das Label „Posteingang“ fällt weg. Ohne `in:inbox` findet die Suche die Mail weiter."""
    roh = tomllib.loads((Path(__file__).parent.parent / "config.example.toml").read_text(encoding="utf-8"))["gmail"]
    for suche in (roh["suche"], roh["suche_mail"], config.Konfiguration.gmail_suche):
        assert "inbox" not in suche.lower() and "archive" not in suche.lower()
