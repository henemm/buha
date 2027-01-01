"""#503: Ein Lauf sperrt BuHa nur noch, solange er wirklich schreibt; gleichzeitiges Schreiben verliert nichts."""
import fcntl
import multiprocessing
import threading
import time

import pytest

from belege import archiv, bewegungen, buchungen, kontierung, linkreparatur, manifest, vorlage, zuordnung
from belege.cli import main
from belege.eingang import finom, gmail, kern
from conftest import RECHNUNG_249, abruf_249, text_pdf, zahlung, zahlungen_anlegen
from test_499_liegt_bei_datev import NAME, _rechnung
from test_cli import CONFIG
from test_linkreparatur import Bestand

GRUND = "erfundener Grund"


def _eintrag(stand="offen", **mehr):
    return {"stand": stand, "grund": GRUND, "dateiname": "a.pdf", "datum": "2026-12-01", "von": "x@example.com",
            "betreff": "Erfunden", "mail_id": "m1", "teil_id": "1", **mehr}


def _fund(daten, name="a.pdf"):
    return gmail.Fund("m1", "1", name, daten, "2026-12-01T00:00:00+00:00",
                      {"von": "x@example.com", "betreff": "Erfunden", "datum": None, "message_id": None}, False)


def _ist_frei(ordner):
    with open(ordner / "schreiben.lock", "a") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            return False


# ---- Zusammenführen von zustand.json ---------------------------------------------------------------------------

def test_lauf_und_buha_aendern_verschiedenes_beides_bleibt(tmp_path):
    p = tmp_path / "zustand.json"
    kern.speichere_zustand(p, {"stempel": "alt", "anhaenge": {"a": _eintrag(), "b": _eintrag(), "c": _eintrag()}})
    zustand, vorher = kern.lade_stand(p)
    buha = kern.lade_zustand(p)  # während der Lauf rechnet
    vorlage.lasse_weg(buha, "a")
    del buha["anhaenge"]["b"]  # archiviert
    buha["anhaenge"]["neu-buha"] = _eintrag()
    kern.speichere_zustand(p, buha)
    zustand["stempel"] = "neu"
    zustand["anhaenge"]["neu-lauf"] = _eintrag()
    del zustand["anhaenge"]["c"]
    kern.fuehre_zusammen(p, vorher, zustand)
    erg = kern.lade_zustand(p)
    assert erg["stempel"] == "neu" and erg["anhaenge"]["a"]["stand"] == "weglassen"
    assert set(erg["anhaenge"]) == {"a", "neu-buha", "neu-lauf"}


@pytest.mark.parametrize("weg", ["weggelassen", "archiviert"])
def test_derselbe_eintrag_buha_gewinnt(tmp_path, weg):
    p = tmp_path / "zustand.json"
    kern.speichere_zustand(p, {"anhaenge": {"a": _eintrag()}})
    zustand, vorher = kern.lade_stand(p)
    zustand["anhaenge"]["a"]["relevanz_geprueft"] = "2026-12-01"
    kern.speichere_zustand(p, {"anhaenge": {} if weg == "archiviert" else {"a": _eintrag("weglassen")}})
    kern.fuehre_zusammen(p, vorher, zustand)
    assert kern.lade_zustand(p)["anhaenge"] == ({} if weg == "archiviert" else {"a": _eintrag("weglassen")})


def test_inzwischen_archiviertes_wird_kein_offener_anhang(tmp_path):
    p, index, a = tmp_path / "zustand.json", tmp_path / "manifest.jsonl", archiv.LokalesArchiv(tmp_path / "archiv")
    zustand, vorher = kern.lade_stand(p)
    h = kern.sha256(b"erfunden")
    zustand["anhaenge"] = {h: _eintrag(), "b": _eintrag()}
    kern.nimm_auf(a, b"erfunden", dateiname="a.pdf", quelle="hochgeladen", index_pfad=index)  # in BuHa gegeben
    kern.fuehre_zusammen(p, vorher, zustand, index)
    assert set(kern.lade_zustand(p)["anhaenge"]) == {"b"}


def _schreibe_viele(pfad, name, wie):
    for i in range(40):
        if wie == "lauf":
            zustand, vorher = kern.lade_stand(pfad)
            zustand.setdefault("anhaenge", {})[f"{name}-{i}"] = _eintrag()
            time.sleep(0.001)
            kern.fuehre_zusammen(pfad, vorher, zustand)
        else:
            with kern.schreibsperre(pfad, 60):
                zustand = kern.lade_zustand(pfad)
                zustand.setdefault("anhaenge", {})[f"{name}-{i}"] = _eintrag()
                kern.speichere_zustand(pfad, zustand)


def test_gleichzeitige_prozesse_verlieren_nichts(tmp_path):
    p, ctx = tmp_path / "zustand.json", multiprocessing.get_context("spawn")
    wer = [("lauf", "lauf"), ("buha1", "buha"), ("buha2", "buha")]
    prozesse = [ctx.Process(target=_schreibe_viele, args=(p, n, w)) for n, w in wer]
    for x in prozesse:
        x.start()
    for x in prozesse:
        x.join(60)
        assert x.exitcode == 0
    assert set(kern.lade_zustand(p)["anhaenge"]) == {f"{n}-{i}" for n, _ in wer for i in range(40)}


# ---- Die Sperre selbst -----------------------------------------------------------------------------------------

def test_wartet_bis_frei_und_ist_im_thread_verschachtelbar(tmp_path):
    p, drin, ablauf = tmp_path / "zustand.json", threading.Event(), []

    def halten():
        with kern.schreibsperre(p), kern.schreibsperre(p):
            drin.set()
            time.sleep(0.2)
            ablauf.append("erster")

    t = threading.Thread(target=halten)
    t.start()
    drin.wait(5)
    with kern.schreibsperre(p, 5):
        ablauf.append("zweiter")
    t.join()
    assert ablauf == ["erster", "zweiter"]


def test_bleibt_belegt_dann_abbruch_und_danach_wieder_frei(tmp_path):
    p = tmp_path / "zustand.json"
    with open(tmp_path / "schreiben.lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        with pytest.raises(kern.SperreBelegt), kern.schreibsperre(p, 0.1):
            pass
    with kern.schreibsperre(p, 0.1):
        pass


# ---- Archivieren im Lauf ---------------------------------------------------------------------------------------

def test_was_buha_gerade_weglaesst_archiviert_der_lauf_nicht(tmp_path):
    p, a, b = tmp_path / "zustand.json", archiv.LokalesArchiv(tmp_path / "archiv"), gmail.Bericht()
    weg, da = _fund(b"weg"), _fund(b"da", "b.pdf")
    kern.speichere_zustand(p, {"anhaenge": {kern.sha256(b"weg"): _eintrag("weglassen")}})  # nach dem Laden im Lauf
    gmail.abschliesse(a, [weg, da], b, tmp_path / "manifest.jsonl", False, set(), None, (),
                      lambda: kern.archivierschutz(p))
    assert [e.sha256 for e in manifest.lese_index(tmp_path / "manifest.jsonl")] == [kern.sha256(b"da")] == [e.sha256 for e in b.neu]


def test_lauf_haelt_die_schreibsperre_nur_beim_ablegen(tmp_path, monkeypatch):
    p, a = tmp_path / "zustand.json", archiv.LokalesArchiv(tmp_path / "archiv")
    frei, ist_frei = [], lambda: _ist_frei(tmp_path)

    class Stufe:
        def beurteile(self, fund, grund):
            frei.append(("modell", ist_frei()))

    echt = gmail.nimm_fund
    monkeypatch.setattr(gmail, "nimm_fund", lambda *x, **y: (frei.append(("ablegen", ist_frei())), echt(*x, **y)))
    bericht = gmail.Bericht(unklar=[(_fund(b"unklar"), GRUND)])
    gmail.abschliesse(a, [_fund(b"da")], bericht, tmp_path / "m.jsonl", False, set(), Stufe(), (), lambda: kern.archivierschutz(p))
    assert frei == [("ablegen", False), ("modell", True)]


@pytest.mark.parametrize("mail_ist", ["offen", "weggelassen", "archiviert"])
def test_datei_hinter_dem_link_folgt_der_mail(tmp_path, mail_ist):
    """Entscheidet BuHa über die Mail, nachdem der Lauf ihren Link geladen hat, legt der Lauf auch die Datei dahinter nicht ab."""
    p, index, a = tmp_path / "zustand.json", tmp_path / "manifest.jsonl", archiv.LokalesArchiv(tmp_path / "archiv")
    link, mail, andere = _fund(b"%PDF link", "link.pdf"), _fund(b"mail", "mail.eml"), _fund(b"andere", "b.pdf")
    link.teil_id, mail.teil_id, andere.mail_id = gmail.LINK_TEIL, gmail.MAIL_TEIL, "m2"
    if mail_ist == "weggelassen":
        kern.speichere_zustand(p, {"anhaenge": {kern.sha256(b"mail"): _eintrag("weglassen", teil_id=gmail.MAIL_TEIL)}})
    if mail_ist == "archiviert":
        gmail.nimm_fund(a, mail, gmail.Bericht(), index)
    gmail.abschliesse(a, [link, mail, andere], gmail.Bericht(), index, False, set(), None, (), lambda: kern.archivierschutz(p))
    erwartet = {"offen": [link, mail, andere], "weggelassen": [andere], "archiviert": [mail, andere]}[mail_ist]
    assert [e.sha256 for e in manifest.lese_index(index)] == [kern.sha256(f.daten) for f in erwartet]


def test_datei_hinter_dem_link_und_mail_in_einer_sperre(tmp_path):
    p, a, sperren = tmp_path / "zustand.json", archiv.LokalesArchiv(tmp_path / "archiv"), []
    link, mail = _fund(b"%PDF link", "link.pdf"), _fund(b"mail", "mail.eml")
    link.teil_id, mail.teil_id = gmail.LINK_TEIL, gmail.MAIL_TEIL

    def schutz():
        sperren.append(1)
        return kern.archivierschutz(p)

    gmail.abschliesse(a, [link, mail], gmail.Bericht(), tmp_path / "manifest.jsonl", False, set(), None, (), schutz)
    assert len(sperren) == 1


# ---- Jedes Schreiben des Laufs in der Sperre -------------------------------------------------------------------

@pytest.mark.parametrize("klasse, name, befehl", [
    (bewegungen.Speicher, "speichere", "finom"),
    (zuordnung.Speicher, "ersetzungen_nachtragen", "zuordnen"),
    (buchungen.Speicher, "speichere", "kontieren")])
def test_lauf_schreibt_in_die_datenbank_nur_in_der_schreibsperre(tmp_path, monkeypatch, klasse, name, befehl):
    """Sonst scheitert der Lauf an „database is locked“, wenn BuHa länger in einer Transaktion ist."""
    (tmp_path / "konto.csv").write_text("erfunden", encoding="utf-8")
    (tmp_path / "config.toml").write_text(CONFIG + '[zuordnung]\nab = "2026-10-01"\n[kontierung]\nkontoblatt = "konto.csv"\n',
                                          encoding="utf-8")
    zahlungen_anlegen(tmp_path / "bewegungen.sqlite", [zahlung("Z1", "2026-10-01", -11900, NAME)])

    async def keine(*_):
        return []

    monkeypatch.setattr(finom, "hole_bewegungen", keine)
    monkeypatch.setattr(kontierung, "lies_kontoblatt", lambda _: ["erfunden"])
    monkeypatch.setattr(kontierung, "lies_kreditoren", lambda _: {})
    monkeypatch.setattr(kontierung, "lerne", lambda _: kontierung.Regelwerk())
    echt, frei = getattr(klasse, name), []
    monkeypatch.setattr(klasse, name, lambda *x, **y: (frei.append(_ist_frei(tmp_path)), echt(*x, **y))[1])
    assert main(["--config", str(tmp_path / "config.toml"), befehl]) == 0
    assert frei == [False]


def test_link_nachladen_ordnet_nur_in_der_schreibsperre_zu(tmp_path, monkeypatch):
    b = Bestand(tmp_path)
    b.zuordnen(("Z1", b.mail(), 11900, "eindeutig"))
    echt, frei = zuordnung.Speicher.ergaenze_wie, []
    monkeypatch.setattr(zuordnung.Speicher, "ergaenze_wie", lambda *x: (frei.append(_ist_frei(tmp_path)), echt(*x))[1])
    linkreparatur.nachladen(b.archiv, b.index, b.speicher, abruf_249(text_pdf(RECHNUNG_249)), None, "2027-01-01T00:00:00+00:00",
                            schutz=lambda: kern.archivierschutz(tmp_path / "zustand.json"))
    assert frei == [False]


# ---- Zuordnen: BuHa entscheidet, während der Lauf liest --------------------------------------------------------

@pytest.mark.parametrize("wann", ["nie", "beim Lesen"])
def test_zuordnen_gilt_was_buha_waehrend_des_lesens_entschieden_hat(tmp_path, monkeypatch, wann):
    """„Kein Beleg“ an der Rechnung, während der Lauf den DATEV-Bestand liest: Sie wird der Zahlung nicht mehr zugeordnet."""
    (tmp_path / "config.toml").write_text(CONFIG + '[erkennung]\nbestand = "bestand"\n[zuordnung]\nab = "2026-10-01"\n', encoding="utf-8")
    (tmp_path / "bestand").mkdir()
    sha = kern.nimm_auf(archiv.LokalesArchiv(tmp_path / "archiv"), _rechnung("30.09.2026"), dateiname="r.pdf", quelle="datei",
                        index_pfad=tmp_path / "manifest.jsonl").eintrag.sha256
    db = tmp_path / "bewegungen.sqlite"
    zahlungen_anlegen(db, [zahlung("Z1", "2026-10-01", -11900, NAME)])
    echt = zuordnung.lies_bestand

    def lesen(*a):
        if wann == "beim Lesen":
            with kern.schreibsperre(tmp_path / "zustand.json"):  # frei, obwohl der Lauf gerade arbeitet
                zuordnung.Speicher(db).stimmt_nicht(sha, zuordnung.KEIN_BELEG, kern.jetzt_utc())
        return echt(*a)

    monkeypatch.setattr(zuordnung, "lies_bestand", lesen)
    assert main(["--config", str(tmp_path / "config.toml"), "zuordnen"]) == 0
    assert zuordnung.Speicher(db).lese()[1] == ([("Z1", sha)] if wann == "nie" else [])


@pytest.mark.parametrize("schon_archiviert", [False, True])
def test_link_nachladen_laesst_liegen_was_buha_waehrend_des_ladens_weglaesst(tmp_path, schon_archiviert):
    b, p, daten = Bestand(tmp_path), tmp_path / "zustand.json", text_pdf(RECHNUNG_249)
    b.zuordnen(("Z1", b.mail(), 11900, "eindeutig"))
    h, echt = kern.sha256(daten), abruf_249(daten)
    if schon_archiviert:
        kern.nimm_auf(b.archiv, daten, dateiname="r.pdf", quelle="datei", index_pfad=b.index)
    vorher = b.index.read_bytes()

    def abruf(url, **_):
        with kern.schreibsperre(p):  # BuHa, während der Lauf lädt
            kern.speichere_zustand(p, {"anhaenge": {h: _eintrag("weglassen")}})
        return echt(url)

    erg = linkreparatur.nachladen(b.archiv, b.index, b.speicher, abruf, None, "2027-01-01T00:00:00+00:00",
                                  schutz=lambda: kern.archivierschutz(p))
    assert [e for _, e in erg] == ["in BuHa weggelassen"]
    assert b.index.read_bytes() == vorher and ("Z1", h) not in b.speicher.lese()[1]
