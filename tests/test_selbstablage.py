"""#180, ADR-0046: sichere Funde der Belegrecherche selbst ablegen und zuordnen.

Schnittstelle (belege.selbstablage):
- `lege_selbst_ab(k, service, *, heute) -> Ablage(abgelegt, gedeckt, fehler)`: nur bei `k.recherche_aktiv`,
  `k.recherche_selbst_ablegen` und gesetzter `k.recherche_schwelle_sicher`. Postfach- oder Merklisten-Fund ins Archiv und
  zugeordnet mit Regel `recherche`; DATEV-Fund nur gedeckt (Regel `recherche`), nie im Archiv.
- `ablegbar(zeile, schwelle) -> bool`: feste Bedingungen an die Zeile der Tabelle `recherche`.
- Einstellung `[recherche] selbst_ablegen` (Vorgabe false); `belege recherche` meldet „Selbst abgelegt: …“ nur mit Zahlen.
Nur erfundene Daten; `claude` ist immer eine Attrappe, Gmail immer test_gmail.SuchGmail.
"""

import hashlib
import json
import sqlite3

import pytest

from conftest import FakeClaude, anhang
from test_recherche import (HEUTE, MUSTER_VON, RECHNUNG_99, RECHNUNG_119, bestand_anlegen, bestand_roh, cli_lauf, fall,
                            lauf, rechnung, rechnungsmail, waehle, zahlung_a, zeilen)

assert fall  # Fixture aus test_recherche
SHA_119 = hashlib.sha256(RECHNUNG_119).hexdigest()
MAIL = {"m-rechnung": rechnungsmail("Ihre Rechnung RE-2026-0042", RECHNUNG_119)}
WAHL = "Ihre Rechnung RE-2026-0042"


def ablegen(m, heute=HEUTE):
    from belege import selbstablage

    return selbstablage.lege_selbst_ab(m.konfig, m.service, heute=heute)


def bereit(fall, mails=None, *, schwelle=60, selbst=True, einschaetzung=90, **kw):
    """Zahlung Z-A, ein Recherchelauf mit der Modell-Attrappe; danach Schalter und Schwelle wie angegeben."""
    m = fall([zahlung_a()], MAIL if mails is None else mails, **kw)
    lauf(m, FakeClaude(waehle(WAHL, einschaetzung)))
    m.konfig.recherche_schwelle_sicher, m.konfig.recherche_selbst_ablegen = schwelle, selbst
    return m


def zuordnungen(m) -> list[tuple]:
    db = sqlite3.connect(m.bewegungen)
    try:
        return db.execute("SELECT finom_id, sha256, regel FROM zuordnung ORDER BY rowid").fetchall()
    except sqlite3.OperationalError:
        return []
    finally:
        db.close()


def deckungen(m) -> list[tuple]:
    db = sqlite3.connect(m.bewegungen)
    try:
        return db.execute("SELECT finom_id, sha256, regel FROM datev_deckung ORDER BY rowid").fetchall()
    except sqlite3.OperationalError:
        return []
    finally:
        db.close()


def nichts_passiert(m, a) -> None:
    assert (a.abgelegt, a.gedeckt, a.fehler) == (0, 0, 0)
    assert m.archiv_dateien() == [] and zuordnungen(m) == [] and deckungen(m) == []


# ---- Ablegen -----------------------------------------------------------------------------------------------------------

def test_sicherer_postfachfund_kommt_ins_archiv_und_wird_mit_regel_recherche_zugeordnet(fall):
    m = bereit(fall)
    (z,) = zeilen(m)
    assert z["quelle"] == "postfach" and z["sicherheit"] >= 60
    a = ablegen(m)
    assert (a.abgelegt, a.gedeckt, a.fehler) == (1, 0, 0)
    assert zuordnungen(m) == [("Z-A", SHA_119, "recherche")]
    assert [e.sha256 for e in m.index()] == [SHA_119]
    assert len(m.archiv_dateien()) >= 1


def test_zweiter_lauf_legt_nichts_doppelt_ab(fall):
    m = bereit(fall)
    ablegen(m)
    vorher = (m.archiv_dateien(), zuordnungen(m))
    a = ablegen(m)
    assert (a.abgelegt, a.gedeckt, a.fehler) == (0, 0, 0)
    assert (m.archiv_dateien(), zuordnungen(m)) == vorher


def test_merklistenfund_wird_abgelegt_und_aus_der_merkliste_gestrichen(fall):
    a_ = anhang("rechnung.pdf", von=MUSTER_VON, betreff="Ihre Rechnung RE-2026-0042", datum="2026-12-14",
                grund="Erfundener Grund", daten=RECHNUNG_119, mail_id="m-rechnung")
    m = bereit(fall, mails={}, anhaenge=[a_])
    (z,) = zeilen(m)
    assert z["quelle"] == "merkliste"
    a = ablegen(m)
    assert (a.abgelegt, a.fehler) == (1, 0)
    assert zuordnungen(m) == [("Z-A", SHA_119, "recherche")]
    assert SHA_119 not in m.zustand()["anhaenge"]


def test_datev_fund_wird_nur_gedeckt_nie_archiviert(fall):
    m = fall([zahlung_a()], {})
    ordner = bestand_anlegen(m, {"2026/muster-rechnung.pdf": RECHNUNG_119})
    vorher = bestand_roh(ordner)
    lauf(m, FakeClaude(waehle("Quelle: datev", 90)))
    (z,) = zeilen(m)
    assert z["quelle"] == "datev" and z["ausgang"] == "fund"
    m.konfig.recherche_schwelle_sicher, m.konfig.recherche_selbst_ablegen = 60, True
    a = ablegen(m)
    assert (a.abgelegt, a.gedeckt, a.fehler) == (0, 1, 0)
    assert deckungen(m) == [("Z-A", SHA_119, "recherche")]
    assert m.archiv_dateien() == [] and zuordnungen(m) == [] and m.index() == []
    assert bestand_roh(ordner) == vorher


def test_messung_zaehlt_selbst_gedeckte_datev_paare_nicht_als_bestaetigt(fall):
    from belege import recherche

    m = fall([zahlung_a()], {})
    bestand_anlegen(m, {"muster-rechnung.pdf": RECHNUNG_119})
    lauf(m, FakeClaude(waehle("Quelle: datev", 90)))
    m.konfig.recherche_schwelle_sicher, m.konfig.recherche_selbst_ablegen = 60, True
    assert ablegen(m).gedeckt == 1
    assert recherche._datev_paare(m.bewegungen, 10) == []


# ---- Nichts anfassen ---------------------------------------------------------------------------------------------------

def test_schalter_aus_aendert_nichts(fall):
    m = bereit(fall, selbst=False)
    nichts_passiert(m, ablegen(m))


def test_ohne_schwelle_aendert_nichts(fall):
    m = bereit(fall, schwelle=None)
    nichts_passiert(m, ablegen(m))


def test_recherche_abgeschaltet_aendert_nichts(fall):
    m = bereit(fall)
    m.konfig.recherche_aktiv = False
    nichts_passiert(m, ablegen(m))


def test_unter_der_schwelle_bleibt_es_ein_vorschlag(fall):
    m = bereit(fall, schwelle=95)
    nichts_passiert(m, ablegen(m))


def test_unter_dem_boden_auch_bei_niedriger_schwelle_nichts(fall):
    m = bereit(fall, schwelle=10, einschaetzung=50)
    (z,) = zeilen(m)
    assert z["sicherheit"] < 60
    nichts_passiert(m, ablegen(m))


def test_ohne_betragstreffer_nichts(fall):
    m = bereit(fall, mails={"m-rechnung": rechnungsmail(WAHL, RECHNUNG_99)}, schwelle=10)
    nichts_passiert(m, ablegen(m))


def test_naher_zweiter_kandidat_nichts(fall):
    mails = {**MAIL, "m-2": rechnungsmail("Rechnung erneut gesendet", rechnung(zusatz=["Kopie"]), tag="2026-12-15")}
    m = bereit(fall, mails=mails, schwelle=10)
    nichts_passiert(m, ablegen(m))


def test_abgelehnter_fund_bleibt_liegen(fall):
    from belege import recherche

    m = bereit(fall)
    (z,) = zeilen(m)
    recherche._neu_stufen(m.bewegungen, m.konfig)
    (z,) = zeilen(m)
    assert recherche.lehne_ab(m.bewegungen, z)
    nichts_passiert(m, ablegen(m))


def test_als_falsche_zahlung_gesperrtes_paar_bleibt_liegen(fall, monkeypatch):
    from belege import zuordnung

    m = bereit(fall)
    monkeypatch.setattr(zuordnung.Speicher, "gesperrt", lambda self: {("Z-A", SHA_119)})
    nichts_passiert(m, ablegen(m))


def test_weggelassener_anhang_bleibt_liegen(fall):
    a_ = anhang("rechnung.pdf", von=MUSTER_VON, betreff=WAHL, datum="2026-12-14", grund="Erfundener Grund",
                daten=RECHNUNG_119, mail_id="m-rechnung", stand="weglassen")
    m = bereit(fall, anhaenge=[a_])
    nichts_passiert(m, ablegen(m))


def test_als_kein_beleg_markierte_datei_bleibt_liegen(fall, monkeypatch):
    from belege import zuordnung

    m = bereit(fall)
    monkeypatch.setattr(zuordnung, "lies_kein_beleg", lambda pfad: {SHA_119: "2026-12-20"})
    nichts_passiert(m, ablegen(m))


def test_zahlung_mit_eigenbeleg_bleibt_liegen(fall, monkeypatch):
    from belege import zuordnung

    m = bereit(fall)
    monkeypatch.setattr(zuordnung.Speicher, "nur_eigenbeleg", lambda self: {"Z-A"})
    nichts_passiert(m, ablegen(m))


@pytest.mark.parametrize("anders", [
    {"teil_id": "mail"}, {"mail_id": None}, {"quelle": "unbekannt"}, {"ausgang": "nicht_gefunden"}, {"sha256": None},
    {"pruefungen": "kein json"}, {"pruefungen": json.dumps({"betrag_exakt": True})},
    {"pruefungen": json.dumps({"betrag_exakt": False, "zweiter_nahe": False})}, {"sicherheit": None}, {"sicherheit": 59}])
def test_ablegbar_feste_bedingungen(anders):
    from belege import selbstablage

    z = {"ausgang": "fund", "sha256": SHA_119, "sicherheit": 85, "quelle": "postfach", "mail_id": "m-1", "teil_id": "1",
         "pruefungen": json.dumps({"betrag_exakt": True, "zweiter_nahe": False})}
    assert selbstablage.ablegbar(z, 60)
    assert not selbstablage.ablegbar({**z, **anders}, 60)
    assert not selbstablage.ablegbar(z, None)


# ---- Fehler -----------------------------------------------------------------------------------------------------------

def test_verschwundene_datei_zaehlt_als_fehler_ohne_namen_und_aendert_nichts(fall, caplog):
    m = bereit(fall)
    m.service.nachrichten["m-rechnung"] = rechnungsmail(WAHL, b"%PDF-1.4 anderer Inhalt")
    a = ablegen(m)
    assert (a.abgelegt, a.gedeckt, a.fehler) == (0, 0, 1)
    assert m.archiv_dateien() == [] and zuordnungen(m) == []
    text = caplog.text.lower()
    for privat in ("musterhandel", "119", "re-2026-0042", "z-a", SHA_119[:12]):
        assert privat not in text


def test_fehler_beim_ablegen_rollt_die_zuordnung_zurueck(fall, monkeypatch):
    from belege import vorlage

    m = bereit(fall)

    def kaputt(*a, **kw):
        raise OSError("Archiv nicht erreichbar (Attrappe)")
    monkeypatch.setattr(vorlage, "lege_ab", kaputt)
    a = ablegen(m)
    assert (a.abgelegt, a.fehler) == (0, 1)
    assert zuordnungen(m) == []


# ---- Einstellung und Kommandozeile -------------------------------------------------------------------------------------

def test_einstellung_selbst_ablegen(tmp_path):
    from belege import config

    p = tmp_path / "config.toml"
    p.write_text('[archiv]\ntyp = "lokal"\npfad = "archiv"\n', encoding="utf-8")
    assert config.lade(p).recherche_selbst_ablegen is False
    p.write_text(p.read_text() + "[recherche]\nselbst_ablegen = true\n", encoding="utf-8")
    assert config.lade(p).recherche_selbst_ablegen is True


def test_cli_meldet_selbst_abgelegt_nur_mit_zahlen(fall, monkeypatch, capsys):
    m = fall([zahlung_a()], MAIL)
    code, _ = cli_lauf(m, monkeypatch, FakeClaude(waehle(WAHL, 90)),
                       "aktiv = true\ntage_nachlauf = 0\nschwelle_sicher = 60\nselbst_ablegen = true\n")
    aus = capsys.readouterr().out
    assert code == 0
    assert "Selbst abgelegt: 1 abgelegt, 0 gedeckt (DATEV), 0 Fehler" in aus
    for privat in ("Musterhandel", "119", "RE-2026-0042", "Z-A"):
        assert privat not in aus
    assert zuordnungen(m) == [("Z-A", SHA_119, "recherche")]


def test_cli_ohne_schalter_keine_zeile_und_nichts_abgelegt(fall, monkeypatch, capsys):
    m = fall([zahlung_a()], MAIL)
    code, _ = cli_lauf(m, monkeypatch, FakeClaude(waehle(WAHL, 90)), "aktiv = true\ntage_nachlauf = 0\nschwelle_sicher = 60\n")
    assert code == 0 and "Selbst abgelegt" not in capsys.readouterr().out
    assert zuordnungen(m) == [] and m.archiv_dateien() == []


# ---- Gegenprüfung: Datei schon per DATEV gedeckt, Merkliste nach gescheitertem Commit -----------------------------------

def test_datei_die_schon_eine_andere_zahlung_per_datev_deckt_kommt_nicht_ins_archiv(fall):
    from belege import zuordnung
    from belege.eingang import kern

    m = bereit(fall)
    assert zuordnung.Speicher(m.bewegungen).decke_einzeln("Z-ANDERE", SHA_119, 11900, kern.jetzt_utc())
    a = ablegen(m)
    assert (a.abgelegt, a.gedeckt) == (0, 0)
    assert m.archiv_dateien() == [] and zuordnungen(m) == []


def test_503_was_waehrend_des_laufs_abgelehnt_wird_bleibt_liegen(fall, monkeypatch):
    from belege import selbstablage

    m, echt, aufrufe = bereit(fall), selbstablage._auswahl, []

    def auswahl(*a):  # ab dem zweiten Lesen hat BuHa den Fund abgelehnt
        aufrufe.append(a)
        return echt(*a) if len(aufrufe) == 1 else []
    monkeypatch.setattr(selbstablage, "_auswahl", auswahl)
    nichts_passiert(m, ablegen(m))
    assert len(aufrufe) == 2


@pytest.mark.parametrize("quelle", ["postfach", "merkliste", "datev"])
def test_503_holen_und_suchen_laufen_ohne_schreibsperre(fall, monkeypatch, quelle):
    """Ein langsames Postfach oder ein großer DATEV-Bestand darf BuHa nicht sperren."""
    from belege import recherche
    from belege.eingang import imap
    from test_503_schreibsperre import _ist_frei

    if quelle == "datev":
        m = fall([zahlung_a()], {})
        bestand_anlegen(m, {"muster-rechnung.pdf": RECHNUNG_119})
        lauf(m, FakeClaude(waehle("Quelle: datev", 90)))
        m.konfig.recherche_schwelle_sicher, m.konfig.recherche_selbst_ablegen = 60, True
    elif quelle == "merkliste":
        m = bereit(fall, mails={}, anhaenge=[anhang("rechnung.pdf", von=MUSTER_VON, betreff=WAHL, datum="2026-12-14",
                                                    grund="Erfundener Grund", daten=RECHNUNG_119, mail_id="m-rechnung")])
    else:
        m = bereit(fall)
    frei = []
    for modul, name in ((imap, "hole_vorgemerkt"), (recherche, "bestand_datei")):
        echt = getattr(modul, name)
        monkeypatch.setattr(modul, name, lambda *a, _echt=echt: (frei.append(_ist_frei(m.konfig.zustand_pfad.parent)), _echt(*a))[1])
    a = ablegen(m)
    assert (a.abgelegt + a.gedeckt, a.fehler) == (1, 0)
    assert frei == [True]


def test_merklisteneintrag_bleibt_wenn_die_zuordnung_scheitert(fall, monkeypatch):
    from belege import zuordnung
    from belege.eingang import kern

    a_ = anhang("rechnung.pdf", von=MUSTER_VON, betreff=WAHL, datum="2026-12-14", grund="Erfundener Grund",
                daten=RECHNUNG_119, mail_id="m-rechnung")
    m = bereit(fall, mails={}, anhaenge=[a_])
    gespeichert = []
    monkeypatch.setattr(kern, "speichere_zustand", lambda pfad, z: gespeichert.append(json.loads(json.dumps(z))))
    echt = zuordnung.Speicher.nachreichen

    def scheitert(self, *a, ablegen=None, **kw):
        echt(self, *a, ablegen=ablegen, **kw)
        raise RuntimeError("Commit gescheitert (Attrappe)")
    monkeypatch.setattr(zuordnung.Speicher, "nachreichen", scheitert)
    from belege import selbstablage

    zustand = {}
    monkeypatch.setattr(kern, "lade_zustand", lambda pfad, _echt=kern.lade_zustand: zustand.setdefault("z", _echt(pfad)))
    assert selbstablage.lege_selbst_ab(m.konfig, m.service, heute=HEUTE).fehler == 1
    assert SHA_119 in zustand["z"]["anhaenge"] and gespeichert == []


def test_aelterer_fund_zaehlt_nicht_wenn_die_neueste_zeile_nichts_fand(fall):
    m = bereit(fall)
    db = sqlite3.connect(m.bewegungen)
    db.execute("INSERT INTO recherche (finom_id, zeitpunkt, ausgang, kandidaten_hash) VALUES "
               "('Z-A', '2026-12-27T05:17:00+00:00', 'nicht_gefunden', 'h-neu')")
    db.commit()
    db.close()
    nichts_passiert(m, ablegen(m))


def test_zahlung_kein_beleg_noetig_bleibt_liegen(fall, monkeypatch):
    from belege import zuordnung

    m = bereit(fall)
    echt = zuordnung.lies_offene_zahlungen
    monkeypatch.setattr(zuordnung, "lies_offene_zahlungen",
                        lambda *a, **kw: [z for z in echt(*a, **kw) if z["finom_id"] != "Z-A"])
    nichts_passiert(m, ablegen(m))
