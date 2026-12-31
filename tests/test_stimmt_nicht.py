"""#375: „Stimmt nicht“ (kein Beleg, falsche Zahlung): nur ergänzende Einträge, wirksam beim Lesen."""
from __future__ import annotations

import contextlib
import dataclasses
import random
import sqlite3

import pytest

from belege import belegpruefung, recherche, zuordnung
from belege.eingang import nachsuche
from test_zuordnung import b, t

AB, BIS = "2026-01-01", "2026-12-31"


def _db(tmp_path, transaktionen, belege, paare):
    """bewegungen.sqlite mit erfundenen Zahlungen, Angaben und Paaren (finom_id, sha256, Cent, Regel)."""
    pfad = tmp_path / "bewegungen.sqlite"
    db = sqlite3.connect(pfad)
    db.execute("CREATE TABLE transaktion (finom_id TEXT PRIMARY KEY, datum TEXT, betrag INTEGER, gegenpartei TEXT, zweck TEXT, "
               "status TEXT, waehrung TEXT, iban TEXT)")
    db.executemany("INSERT INTO transaktion VALUES (?, ?, ?, ?, ?, 'Completed', 'EUR', NULL)",
                   [(x["finom_id"], x["datum"], x["betrag"], x["gegenpartei"], x["zweck"]) for x in transaktionen])
    db.commit()
    db.close()
    s = zuordnung.Speicher(pfad)
    s.speichere(dict(belege), paare, "2026-04-11T05:00:00+00:00")
    return s


def _einfach(tmp_path):
    return _db(tmp_path, [t("Z1")], [b("B1")], [("Z1", "B1", 11900, "name")])


def _offen(s):
    return [z["finom_id"] for z in zuordnung.lies_offene_zahlungen(s.pfad, AB, BIS)]


def _roh(s, tabelle="zuordnung"):
    db = sqlite3.connect(s.pfad)
    try:
        return db.execute(f"SELECT * FROM {tabelle} ORDER BY 1, 2").fetchall()
    finally:
        db.close()


def test_kein_beleg_loest_die_zuordnung_und_aendert_keine_zeile(tmp_path):
    s = _einfach(tmp_path)
    vorher = _roh(s)
    assert _offen(s) == []
    assert s.stimmt_nicht("B1", "kein_beleg", "2026-04-12T08:00:00+00:00") == ["Z1"]
    assert _roh(s) == vorher  # nur ergänzt
    assert _offen(s) == ["Z1"]
    assert zuordnung.lies_kein_beleg(s.pfad) == {"B1": "2026-04-12T08:00:00+00:00"}
    assert zuordnung.lies_freie_belege(s.pfad)[0] == {}  # nie ein Vorschlag
    assert s.stimmt_nicht("B1", "kein_beleg", "2026-04-13T08:00:00+00:00") is None  # schon markiert


def test_falsche_zahlung_loest_nur_die_zuordnung(tmp_path):
    s = _einfach(tmp_path)
    assert s.stimmt_nicht("B1", "falsche_zahlung", "j") == ["Z1"]
    assert _offen(s) == ["Z1"]
    assert zuordnung.lies_kein_beleg(s.pfad) == {}
    assert set(zuordnung.lies_freie_belege(s.pfad)[0]) == {"B1"}  # von Hand weiter zuzuordnen
    assert s.stimmt_nicht("B1", "falsche_zahlung", "j") is None  # nichts mehr zu lösen


@pytest.mark.parametrize("grund", ["kein_beleg", "falsche_zahlung"])
def test_ruecknahme_stellt_den_stand_wieder_her(tmp_path, grund):
    s = _einfach(tmp_path)
    vorher = s.lese()[1]
    s.stimmt_nicht("B1", grund, "j1")
    assert s.stimmt_nicht_zurueck("B1", "j2") == ["Z1"]
    assert (s.lese()[1], _offen(s), zuordnung.lies_kein_beleg(s.pfad)) == (vorher, [], {})
    assert s.stimmt_nicht_zurueck("B1", "j3") is None  # nur einmal
    assert s.stimmt_nicht("B1", grund, "j4") == ["Z1"]  # danach wieder möglich


def test_ruecknahme_laesst_eine_inzwischen_vergebene_zahlung_in_ruhe(tmp_path):
    s = _db(tmp_path, [t("Z1")], [b("B1"), b("B2")], [("Z1", "B1", 11900, "name")])
    s.stimmt_nicht("B1", "kein_beleg", "j1")
    assert s.nachreichen("Z1", "B2", 11900, "j2", regel="manuell")
    assert s.stimmt_nicht_zurueck("B1", "j3") == []  # wieder prüfbar, die Zahlung behält B2
    assert zuordnung.lies_kein_beleg(s.pfad) == {}
    assert s.lese()[1] == [("Z1", "B2")]


def test_ruecknahme_falsche_zahlung_geht_nicht_wenn_die_zahlung_vergeben_ist(tmp_path):
    s = _einfach(tmp_path)
    s.stimmt_nicht("B1", "falsche_zahlung", "j1")
    assert s.kein_beleg("Z1", "Privat", "j2")
    assert s.stimmt_nicht_zurueck("B1", "j3") is None
    assert s.lese()[1] == []


def test_ohne_zahlung_und_unbekannter_grund(tmp_path):
    s = _db(tmp_path, [t("Z1")], [b("B1")], [])
    assert s.stimmt_nicht("B1", "falsche_zahlung", "j") is None
    assert s.stimmt_nicht("B1", "kein_beleg", "j") == []
    with pytest.raises(ValueError):
        s.stimmt_nicht("B1", "anderes", "j")


def test_eintraege_sind_unveraenderbar(tmp_path):
    s = _einfach(tmp_path)
    s.stimmt_nicht("B1", "kein_beleg", "j")
    db = sqlite3.connect(s.pfad)
    for sql in ("UPDATE einspruch SET gilt = 1", "DELETE FROM einspruch",
                "INSERT OR REPLACE INTO einspruch SELECT * FROM einspruch"):
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(sql)
    db.close()


def test_lauf_bildet_ein_geloestes_paar_nicht_wieder_und_findet_den_richtigen_beleg():
    z, belege = [t("Z1")], [b("B1"), b("B2", datum="2026-04-03")]
    assert zuordnung.ordne_zu(z, belege, set()) == []  # mehrdeutig
    assert [p[:2] for p in zuordnung.ordne_zu(z, belege, set(), gesperrt={("Z1", "B1")})] == [("Z1", "B2")]
    assert zuordnung.ordne_zu(z, belege[:1], set(), gesperrt={("Z1", "B1")}) == []
    fremd = [t("Z1", gegen="Fremd", zweck="Fremd", datum="2026-04-04T09:00:00+00:00")]
    assert [p[3] for p in zuordnung.ordne_zu(fremd, belege[:1], set())] == ["eindeutig"]
    assert zuordnung.ordne_zu(fremd, belege[:1], set(), gesperrt={("Z1", "B1")}) == []


def test_gesperrt_nennt_nur_falsche_zahlungen(tmp_path):
    s = _db(tmp_path, [t("Z1"), t("Z2")], [b("B1"), b("B2")], [("Z1", "B1", 11900, "name"), ("Z2", "B2", 11900, "name")])
    s.stimmt_nicht("B1", "falsche_zahlung", "j")
    s.stimmt_nicht("B2", "kein_beleg", "j")
    assert s.gesperrt() == {("Z1", "B1")}


def test_sammelzahlung_wird_ganz_wieder_offen_und_die_anderen_belege_frei(tmp_path):
    s = _db(tmp_path, [t("Z1", betrag=-30000)], [b("B1", "100.00"), b("B2", "200.00")],
            [("Z1", "B1", 10000, "sammel-name"), ("Z1", "B2", 20000, "sammel-name")])
    assert s.stimmt_nicht("B1", "kein_beleg", "j1") == ["Z1"]
    assert (_offen(s), s.gesperrt()) == (["Z1"], set())
    assert set(zuordnung.lies_freie_belege(s.pfad)[0]) == {"B2"}
    s.stimmt_nicht_zurueck("B1", "j2")
    assert zuordnung.lies_euro(s.pfad) == {"B1": 10000, "B2": 20000}


def test_mail_und_datei_an_derselben_zahlung(tmp_path):
    """#278: Ist nur die Mail kein Beleg, behält die Zahlung die Datei; „falsche Zahlung“ löst beide."""
    paare = [("Z1", "MAIL", 11900, "nummer"), ("Z1", "DATEI", 11900, "nummer")]
    s = _db(tmp_path, [t("Z1")], [b("MAIL"), b("DATEI")], paare)
    assert s.stimmt_nicht("MAIL", "kein_beleg", "j") == []
    assert (_offen(s), s.lese()[1]) == ([], [("Z1", "DATEI")])
    assert s.stimmt_nicht_zurueck("MAIL", "j") == ["Z1"]
    assert s.stimmt_nicht("DATEI", "falsche_zahlung", "j") == ["Z1"]
    assert s.gesperrt() == {("Z1", "MAIL"), ("Z1", "DATEI")}


def test_teilzahlungen_werden_alle_geloest(tmp_path):
    s = _db(tmp_path, [t("Z1", betrag=-5000), t("Z2", betrag=-3000)], [b("B1")],
            [("Z1", "B1", 5000, "teil"), ("Z2", "B1", 3000, "teil")])
    assert s.stimmt_nicht("B1", "falsche_zahlung", "j") == ["Z1", "Z2"]
    assert zuordnung.lies_teilzahlungen(s.pfad) == {}


def test_geloestes_paar_von_hand_wieder_zuordnen_gilt_mit_neuer_regel(tmp_path):
    s = _db(tmp_path, [t("Z1", betrag=-30000)], [b("B1", "300.00"), b("B2", "1.00")],
            [("Z1", "B1", 10000, "sammel-name"), ("Z1", "B2", 20000, "sammel-name")])
    s.stimmt_nicht("B1", "falsche_zahlung", "j1")
    assert s.nachreichen("Z1", "B1", 30000, "j2", regel="manuell")
    assert (_offen(s), zuordnung.lies_euro(s.pfad), s.bestaetigte()) == ([], {"B1": 30000}, [("Z1", "B1")])
    assert s.stimmt_nicht_zurueck("B1", "j3") is None  # die neuere Entscheidung gilt
    s.stimmt_nicht("B1", "falsche_zahlung", "j4")
    s.stimmt_nicht_zurueck("B1", "j5")
    assert zuordnung.lies_euro(s.pfad) == {"B1": 30000}


def test_von_hand_zuordnen_hebt_die_markierung_kein_beleg_auf(tmp_path):
    s = _einfach(tmp_path)
    s.stimmt_nicht("B1", "kein_beleg", "j1")
    assert s.nachreichen("Z1", "B1", 11900, "j2")
    assert (zuordnung.lies_kein_beleg(s.pfad), s.lese()[1]) == ({}, [("Z1", "B1")])
    assert s.stimmt_nicht_zurueck("B1", "j3") is None


def test_lauf_speichert_kein_paar_mit_einem_inzwischen_markierten_beleg(tmp_path):
    s = _db(tmp_path, [t("Z1")], [b("B1")], [])
    s.stimmt_nicht("B1", "kein_beleg", "j1")
    s.speichere({}, [("Z1", "B1", 11900, "name")], "j2")
    assert (s.lese()[1], _roh(s)) == ([], [])


def test_alle_leser_sehen_nur_geltende_zuordnungen(tmp_path):
    s = _db(tmp_path, [t("Z1")], [b("B1")], [("Z1", "B1", 11900, "nummer")])
    assert recherche._paare(s.pfad, 5) and recherche._lernstoff(s.pfad)[1] and nachsuche.lies_paare(s.pfad)[0]
    s.stimmt_nicht("B1", "kein_beleg", "j")
    assert recherche._paare(s.pfad, 5) == [] and recherche._lernstoff(s.pfad)[1] == []
    assert nachsuche.lies_paare(s.pfad) == ([], [])
    assert recherche._vergeben(s.pfad, ()) == {"B1"}  # kein Fund mehr
    zahlungen, vergeben, angaben = belegpruefung.lies_bewegungen(s.pfad)
    assert (len(zahlungen), vergeben, angaben) == (1, set(), {})
    assert zuordnung.lies_belegte_zahlungen(s.pfad, AB, BIS) == [] and not s.vergeben("B1") and s.bestaetigte() == []


def test_alter_speicher_ohne_tabelle_bleibt_lesbar_und_unveraendert(tmp_path):
    s = _einfach(tmp_path)
    db = sqlite3.connect(s.pfad)
    db.execute("DROP TABLE einspruch")
    db.close()
    assert (_offen(s), zuordnung.lies_kein_beleg(s.pfad)) == ([], {})
    assert zuordnung.lies_kein_beleg(tmp_path / "fehlt.sqlite") == {}
    db = sqlite3.connect(s.pfad)
    assert not db.execute("SELECT 1 FROM sqlite_master WHERE name = 'einspruch'").fetchone()
    db.close()


# ---- Rücknahme nach weiteren Entscheidungen: alter Stand oder gar nichts ----------------------------------------

J = "2026-04-12T08:00:00+00:00"  # alles in derselben Sekunde: die Reihenfolge hängt nicht am Zeitstempel (F007)
ZWEI = [b("B1", "100.00"), b("B2", "200.00")]
SAMMEL = [("Z1", "B1", 10000, "sammel-name"), ("Z1", "B2", 20000, "sammel-name")]
MAIL_DATEI = [("Z1", "MAIL", 11900, "nummer"), ("Z1", "DATEI", 11900, "nummer")]


def _sammel(tmp_path):
    return _db(tmp_path, [t("Z1", betrag=-30000), t("Z2", betrag=-20000)], ZWEI, SAMMEL)


def test_ruecknahme_stellt_eine_sammelzahlung_nie_halb_her(tmp_path):  # F001
    s = _sammel(tmp_path)
    s.stimmt_nicht("B1", "kein_beleg", J)
    assert s.nachreichen("Z2", "B2", 20000, J, regel="manuell")
    assert s.stimmt_nicht_zurueck("B1", J) == []
    assert (s.lese()[1], zuordnung.lies_kein_beleg(s.pfad)) == ([("Z2", "B2")], {})


@pytest.mark.parametrize("grund", ["kein_beleg", "falsche_zahlung"])
@pytest.mark.parametrize("folge", [("B1", "B2"), ("B2", "B1")])
def test_sammelzahlung_mit_zwei_markierten_belegen_gilt_erst_nach_beiden_ruecknahmen(tmp_path, folge, grund):  # F002a
    s = _sammel(tmp_path)
    s.stimmt_nicht("B1", grund, J)
    assert s.stimmt_nicht("B2", "kein_beleg", J) == []
    assert s.stimmt_nicht_zurueck(folge[0], J) == []
    assert (s.lese()[1], set(zuordnung.lies_kein_beleg(s.pfad)) - {"B1", "B2"}) == ([], set())
    assert s.stimmt_nicht_zurueck(folge[1], J) == ["Z1"]
    assert (sorted(s.lese()[1]), zuordnung.lies_kein_beleg(s.pfad)) == ([("Z1", "B1"), ("Z1", "B2")], {})


@pytest.mark.parametrize("folge", [("MAIL", "DATEI"), ("DATEI", "MAIL")])
@pytest.mark.parametrize("grund", ["kein_beleg", "falsche_zahlung"])
def test_mail_und_datei_beide_zurueck_gibt_den_alten_stand(tmp_path, folge, grund):  # F002b, F006
    s = _db(tmp_path, [t("Z1")], [b("MAIL"), b("DATEI")], MAIL_DATEI)
    s.stimmt_nicht("DATEI", grund, "2026-04-12T08:00:01+00:00")
    s.stimmt_nicht("MAIL", "kein_beleg", "2026-04-12T08:00:02+00:00")
    s.stimmt_nicht_zurueck(folge[0], "2026-04-12T08:00:03+00:00")
    markiert = set(zuordnung.lies_kein_beleg(s.pfad))
    assert not {x for _, x in s.lese()[1]} & markiert and folge[1] not in {x for _, x in s.lese()[1]}
    s.stimmt_nicht_zurueck(folge[1], "2026-04-12T08:00:04+00:00")
    assert (sorted(s.lese()[1]), _offen(s), s.gesperrt()) == ([("Z1", "DATEI"), ("Z1", "MAIL")], [], set())


def test_ruecknahme_ueberschreibt_keine_juengere_entscheidung_zum_anderen_beleg(tmp_path):  # F002c
    s = _sammel(tmp_path)
    s.stimmt_nicht("B1", "kein_beleg", J)
    assert s.nachreichen("Z1", "B2", 30000, J, regel="manuell")
    s.stimmt_nicht("B2", "falsche_zahlung", J)
    assert s.stimmt_nicht_zurueck("B1", J) == []
    assert (s.lese()[1], s.gesperrt()) == ([], {("Z1", "B2")})


def test_ruecknahme_gibt_einem_beleg_nie_zwei_zahlungen(tmp_path):
    """B2 gehörte beim Markieren schon zu Z2: Die alte Sammelzahlung Z1 kommt mit seiner Rücknahme nicht zurück."""
    s = _sammel(tmp_path)
    s.stimmt_nicht("B1", "kein_beleg", J)
    s.nachreichen("Z2", "B2", 20000, J, regel="manuell")
    s.stimmt_nicht("B2", "kein_beleg", J)
    assert s.stimmt_nicht_zurueck("B1", J) == []
    assert s.stimmt_nicht_zurueck("B2", J) == ["Z2"]
    assert s.lese()[1] == [("Z2", "B2")]


def test_ruecknahme_in_derselben_sekunde_laesst_die_neue_zuordnung(tmp_path):  # F007
    s = _db(tmp_path, [t("Z1")], [b("B1"), b("B2")], [("Z1", "B1", 11900, "name")])
    s.stimmt_nicht("B1", "falsche_zahlung", J)
    assert s.nachreichen("Z1", "B2", 11900, J, regel="manuell")
    assert s.stimmt_nicht_zurueck("B1", J) is None
    s.stimmt_nicht("B2", "falsche_zahlung", J)
    assert s.stimmt_nicht_zurueck("B1", J) == ["Z1"]  # die Zahlung ist wieder frei
    assert s.stimmt_nicht_zurueck("B2", J) is None
    assert s.lese()[1] == [("Z1", "B1")]


@pytest.mark.parametrize("grund", ["kein_beleg", "falsche_zahlung"])
@pytest.mark.parametrize("vorher", ["deckung", "ohne"])
def test_schon_vorher_erledigte_zahlung_hindert_die_ruecknahme_nicht(tmp_path, grund, vorher):  # F004
    s = _db(tmp_path, [t("Z1")], [b("B1")], [])
    if vorher == "deckung":
        s.decke([("Z1", "BESTAND", 11900, "name")], J)
    else:
        s.kein_beleg("Z1", "Privat", J)
    s.speichere({}, [("Z1", "B1", 11900, "name")], J)
    assert s.stimmt_nicht("B1", grund, J) == []  # sie ist danach nicht offen
    assert s.stimmt_nicht_zurueck("B1", J) == ["Z1"]
    assert s.lese()[1] == [("Z1", "B1")]


def test_spaetere_deckung_hindert_die_ruecknahme(tmp_path):
    s = _einfach(tmp_path)
    s.stimmt_nicht("B1", "falsche_zahlung", J)
    s.decke([("Z1", "BESTAND", 11900, "name")], J)
    assert s.stimmt_nicht_zurueck("B1", J) is None
    assert s.lese()[1] == []


def test_markierte_datei_haengt_sich_nicht_an_die_zahlung_der_mail(tmp_path):  # F005
    s = _db(tmp_path, [t("Z1")], [b("MAIL"), b("DATEI")], [("Z1", "MAIL", 11900, "nummer")])
    s.stimmt_nicht("DATEI", "kein_beleg", J)
    assert s.ergaenze_wie("MAIL", "DATEI", J) == 0
    assert s.lese()[1] == [("Z1", "MAIL")]


def test_markierte_datei_deckt_keine_zahlung(tmp_path):  # F003
    s = _db(tmp_path, [t("Z1")], [b("B1")], [])
    s.stimmt_nicht("B1", "kein_beleg", J)
    s.decke([("Z1", "B1", 11900, "name")], J)
    assert (s.gedeckte(), _offen(s)) == ([], ["Z1"])


def test_lauf_speichert_eine_sammelzahlung_mit_markiertem_beleg_gar_nicht(tmp_path):
    s = _db(tmp_path, [t("Z1", betrag=-30000)], ZWEI, [])
    s.stimmt_nicht("B1", "kein_beleg", J)
    s.speichere({}, SAMMEL, J)
    assert s.lese()[1] == []


def test_sperre_gilt_fuer_jede_datei_derselben_rechnung():  # H2
    belege = [b("B1", nummer="RE-2026-1"), b("B1b", nummer="RE-2026-1"), b("B2", nummer="RE-2026-2")]
    assert zuordnung.ganze_rechnung({("Z1", "B1")}, belege) == {("Z1", "B1"), ("Z1", "B1b")}
    assert zuordnung.ganze_rechnung(set(), belege) == set()


def _doppel(tmp_path, paare):
    """Zwei Exemplare derselben Rechnung (B1, B1b), zwei Zahlungen in derselben Höhe."""
    return _db(tmp_path, [t("Z1"), t("Z2")], [b("B1", nummer="RE-2026-1"), b("B1b", nummer="RE-2026-1")], paare)


@pytest.mark.parametrize("nummer", [None, "RE-2026-1"])
@pytest.mark.parametrize("umgehaengt", [False, True])
def test_ruecknahme_an_der_mail_uebergeht_keine_juengere_falsche_zahlung_zur_datei(tmp_path, nummer, umgehaengt):  # 2. Runde F001
    s = _db(tmp_path, [t("Z1"), t("Z2")], [b("MAIL", nummer=nummer), b("DATEI", nummer=nummer)], MAIL_DATEI)
    s.stimmt_nicht("MAIL", "kein_beleg", J)
    assert s.stimmt_nicht("DATEI", "falsche_zahlung", J) == ["Z1"]
    if umgehaengt:
        assert s.nachreichen("Z2", "DATEI", 11900, J, regel="manuell")
    assert s.stimmt_nicht_zurueck("MAIL", J) == []  # nur die Marke fällt
    assert (s.lese()[1], zuordnung.lies_kein_beleg(s.pfad)) == ([("Z2", "DATEI")] if umgehaengt else [], {})
    if not umgehaengt:  # auch die Datei zurück: der alte Stand
        assert s.gesperrt() == {("Z1", "MAIL"), ("Z1", "DATEI")}
        assert s.stimmt_nicht_zurueck("DATEI", J) == ["Z1"]
        assert (sorted(s.lese()[1]), s.gesperrt()) == ([("Z1", "DATEI"), ("Z1", "MAIL")], set())


def test_ruecknahme_haengt_eine_rechnung_nie_an_eine_zweite_zahlung(tmp_path):  # 2. Runde F003
    s = _doppel(tmp_path, [("Z1", "B1", 11900, "nummer")])
    s.stimmt_nicht("B1", "falsche_zahlung", J)
    assert s.nachreichen("Z2", "B1b", 11900, J, regel="manuell")
    assert s.stimmt_nicht_zurueck("B1", J) is None
    assert s.lese()[1] == [("Z2", "B1b")]
    s.stimmt_nicht("B1b", "falsche_zahlung", J)
    assert s.stimmt_nicht_zurueck("B1", J) == ["Z1"]  # die Rechnung ist wieder frei


def test_doppel_vorher_an_anderer_zahlung_hindert_die_ruecknahme_nicht(tmp_path):
    s = _doppel(tmp_path, [("Z1", "B1", 11900, "manuell"), ("Z2", "B1b", 11900, "manuell")])
    assert s.stimmt_nicht("B1", "falsche_zahlung", J) == ["Z1"]
    assert s.stimmt_nicht_zurueck("B1", J) == ["Z1"]


def test_beleg_bekommt_auch_mit_doppel_an_anderer_zahlung_nie_zwei_zahlungen(tmp_path):
    s = _db(tmp_path, [t("Z1"), t("Z2"), t("Z3")], [b("B1", nummer="RE-2026-1"), b("B1b", nummer="RE-2026-1")],
            [("Z1", "B1", 11900, "manuell"), ("Z2", "B1b", 11900, "manuell")])
    s.stimmt_nicht("B1", "falsche_zahlung", J)
    with pytest.raises(zuordnung.ZuvielZugeordnet):  # #422: die Rechnung ist über B1b schon voll bezahlt
        s.nachreichen("Z3", "B1", 11900, J, regel="manuell")
    assert s.stimmt_nicht_zurueck("B1", J) == ["Z1"]  # B1 hat keine zweite Zahlung bekommen: die Rücknahme gilt wie vor dem Lösen
    assert s.lese()[1] == [("Z1", "B1"), ("Z2", "B1b")]


def test_ruecknahme_uebergeht_keine_juengere_falsche_zahlung_zum_doppel(tmp_path):
    s = _doppel(tmp_path, [("Z1", "B1", 11900, "nummer")])
    s.stimmt_nicht("B1", "kein_beleg", J)
    s.nachreichen("Z1", "B1b", 11900, J, regel="manuell")
    s.stimmt_nicht("B1b", "falsche_zahlung", J)
    assert s.stimmt_nicht_zurueck("B1", J) == []
    assert s.stimmt_nicht_zurueck("B1b", J) == ["Z1"]
    assert s.lese()[1] == [("Z1", "B1b")]


def test_beide_entscheidungen_zum_selben_beleg_nacheinander_zurueck(tmp_path):  # 2. Runde F004
    s = _einfach(tmp_path)
    s.stimmt_nicht("B1", "falsche_zahlung", J)
    s.stimmt_nicht("B1", "kein_beleg", J)
    assert s.stimmt_nicht_zurueck("B1", J) == []
    assert (s.gesperrt(), s.lese()[1]) == ({("Z1", "B1")}, [])
    assert s.stimmt_nicht_zurueck("B1", J) == ["Z1"]
    assert (s.gesperrt(), s.lese()[1]) == (set(), [("Z1", "B1")])
    assert s.stimmt_nicht_zurueck("B1", J) is None


def test_zurueckgenommene_entscheidung_wirkt_spaeter_nicht_noch_einmal(tmp_path):
    s = _db(tmp_path, [t("Z1")], [b("B1"), b("B2")], [("Z1", "B1", 11900, "name")])
    s.stimmt_nicht("B1", "kein_beleg", J)
    s.nachreichen("Z1", "B2", 11900, J, regel="manuell")
    assert s.stimmt_nicht_zurueck("B1", J) == []
    s.stimmt_nicht("B2", "falsche_zahlung", J)
    assert s.stimmt_nicht_zurueck("B1", J) is None
    assert s.lese()[1] == []


def test_markierte_datei_deckt_auch_von_hand_keine_zahlung(tmp_path):
    s = _db(tmp_path, [t("Z1")], [b("B1")], [])
    s.stimmt_nicht("B1", "kein_beleg", J)
    assert not s.decke_einzeln("Z1", "B1", 11900, J)
    assert (s.gedeckte(), _offen(s)) == ([], ["Z1"])


class _Zufall:
    """Zufällige Folge aller Wege, die Zuordnungen ändern, mit Prüfung nach jedem Schritt."""

    def __init__(self, ordner, saat):
        self.w = random.Random(saat)
        self.betrag = {"Z1": 30000, "Z2": 20000, "Z3": 11900, "Z4": 5000}
        belege = [ZWEI[0], b("B2", "200.00", nummer="RE-2026-2"), b("B2b", "200.00", nummer="RE-2026-2"),
                  b("MAIL", nummer="RE-2026-3"), b("DATEI", nummer="RE-2026-3"), b("B5", "80.00")]
        self.gleiche = {"B2": "B2b", "B2b": "B2", "MAIL": "DATEI", "DATEI": "MAIL"}
        self.s = _db(ordner, [t(f, betrag=-c) for f, c in self.betrag.items()], belege, [
            *SAMMEL, ("Z3", "MAIL", 11900, "nummer"), ("Z3", "DATEI", 11900, "nummer"), ("Z4", "B5", 5000, "teil")])
        self.belege = [x for x, _ in belege]

    def stand(self):
        zeilen = sqlite3.connect(self.s.pfad)
        try:
            deckung = zeilen.execute("SELECT count(*) FROM sqlite_master WHERE name = 'datev_deckung'").fetchone()[0]
            ohne = zeilen.execute("SELECT finom_id FROM ohne_beleg ORDER BY 1").fetchall()
        finally:
            zeilen.close()
        db = zuordnung.lesend(self.s.pfad)
        try:
            paare = sorted(db.execute("SELECT finom_id, sha256, betrag, regel FROM zuordnung").fetchall())
        finally:
            db.close()
        return paare, set(zuordnung.lies_kein_beleg(self.s.pfad)), self.s.gesperrt(), ohne, self.s.gedeckte() if deckung else []

    def schritt(self):
        s, w = self.s, self.w
        f, x = w.choice(list(self.betrag)), w.choice(self.belege)
        art = w.choice(["kein", "kein", "falsch", "falsch", "zurueck", "zurueck", "zurueck", "hand", "hand", "ohne", "ohne-weg", "wie", "decke"])
        if art in ("kein", "falsch"):
            vorher = self.stand()
            if s.stimmt_nicht(x, "kein_beleg" if art == "kein" else "falsche_zahlung", J) is not None and w.random() < 0.4:
                assert s.stimmt_nicht_zurueck(x, J) is not None
                nachher = self.stand()
                assert (nachher[0], nachher[1], nachher[3:]) == (vorher[0], vorher[1], vorher[3:])  # sofort zurück: wie vorher
                assert nachher[2] <= vorher[2]
        elif art == "zurueck":
            vorher = {p[:2] for p in self.stand()[0]}
            s.stimmt_nicht_zurueck(x, J)
            self.pruefe_ruecknahme(vorher)
        elif art == "hand":
            with contextlib.suppress(zuordnung.ZuvielZugeordnet):  # #422: schon zum Teil bezahlt: abgelehnt, nichts geändert
                s.nachreichen(f, x, self.betrag[f], J, regel="manuell")
        elif art == "ohne":
            s.kein_beleg(f, "Privat", J)
        elif art == "ohne-weg":
            s.zurueck(f)
        elif art == "wie":
            s.ergaenze_wie("MAIL", "DATEI", J)
        elif f not in {p[0] for p in s.lese()[1]}:
            s.decke([(f, f"BESTAND-{f}", self.betrag[f], "name")], J)

    def pruefe_ruecknahme(self, vorher):
        """Was wieder gilt, widerspricht keiner jüngeren Entscheidung zu einem anderen Exemplar derselben Rechnung."""
        jetzt, gesperrt = {p[:2] for p in self.stand()[0]}, self.s.gesperrt()
        assert vorher <= jetzt  # eine Rücknahme löst nichts
        zeilen = _roh(self.s, "einspruch")  # nr, vorgang, ausloeser, finom_id, sha256, gilt, grund, …, b_vergeben (Spalte 10)
        for f, x in jetzt - vorher:
            y = self.gleiche.get(x)
            geloest = max(z for z in zeilen if z[3:5] == (f, x) and z[5] == 0)
            assert geloest[10] or not {g for g, w in jetzt if w == y} - {f}
            if (f, y) in gesperrt:
                assert max(z for z in zeilen if z[3:5] == (f, y))[1] < geloest[1]

    def pruefe(self):
        paare, markiert, gesperrt, _, _ = self.stand()
        geltend = {p[:2] for p in paare}
        assert not {x for _, x in geltend} & markiert  # ein markierter Beleg gehört nie zu einer Zahlung
        assert not geltend & gesperrt
        for f in self.betrag:
            an = [p for p in paare if p[0] == f]
            sammel = [p for p in an if p[3].startswith("sammel")]
            assert not sammel or len(sammel) == len(an) and sum(p[2] for p in an) == self.betrag[f]  # ganz oder gar nicht
            assert len(an) < 2 or sammel or {p[1] for p in an} == {"MAIL", "DATEI"}
        for x in self.belege:
            assert len({p[0] for p in paare if p[1] == x}) < 2


@pytest.mark.parametrize("saat", range(40))
def test_zufaellige_folgen_halten_die_regeln_ein(tmp_path, saat):
    z = _Zufall(tmp_path, saat)
    alt = _roh(z.s)
    for _ in range(40):
        z.schritt()
        z.pruefe()
    neu = _roh(z.s)
    assert set(alt) <= set(neu)  # nur ergänzt


def _teil(tmp_path, betraege, brutto="80.00", erste=(("Z1", "B1"),), exemplar=False):
    """#384: Rechnung B1 (und mit `exemplar` ihre Datei B1b) über `brutto`; Zahlungen Z1… mit `betraege` in Cent; die Paare
    in `erste` sind Teilzahlungen vor „Falsche Zahlung“."""
    zahlungen = [t(f"Z{i}", betrag=-c) for i, c in enumerate(betraege, 1)]
    belege = [b("B1", brutto, nummer="RE-2026-8")] + ([b("B1b", brutto, nummer="RE-2026-8")] if exemplar else [])
    cent = {f"Z{i}": c for i, c in enumerate(betraege, 1)}
    return _db(tmp_path, zahlungen, belege, [(f, x, cent[f], "teil") for f, x in erste]), cent


@pytest.mark.parametrize("an", ["B1", "B1b"])
def test_ruecknahme_stellt_die_teilzahlung_neben_der_naechsten_wieder_her(tmp_path, an):  # #384
    s, _ = _teil(tmp_path, [5000, 3000], exemplar=True)
    assert s.stimmt_nicht("B1", "falsche_zahlung", "j1") == ["Z1"]
    s.speichere({}, [("Z2", an, 3000, "teil")], "j2")  # der Lauf ordnet die nächste Teilzahlung zu
    assert s.stimmt_nicht_zurueck("B1", "j3") == ["Z1"]
    assert (_offen(s), sorted(s.lese()[1])) == ([], [("Z1", "B1"), ("Z2", an)])
    assert zuordnung.lies_teilzahlungen(s.pfad) == {} or an == "B1b"  # ganz bezahlt; Exemplare zählt die Liste einzeln


@pytest.mark.parametrize("an", ["B1", "B1b"])
def test_ruecknahme_laesst_die_teilzahlung_offen_wenn_die_summe_nicht_passt(tmp_path, an):  # #384
    s, _ = _teil(tmp_path, [5000, 4000], exemplar=True)
    s.stimmt_nicht("B1", "falsche_zahlung", "j1")
    s.speichere({}, [("Z2", an, 4000, "teil")], "j2")
    assert s.stimmt_nicht_zurueck("B1", "j3") is None
    assert (_offen(s), s.lese()[1]) == (["Z1"], [("Z2", an)])


def test_ruecknahme_laesst_die_teilzahlung_offen_neben_einer_ganzen_zuordnung(tmp_path):  # #384
    s, _ = _teil(tmp_path, [5000, 8000])
    s.stimmt_nicht("B1", "falsche_zahlung", "j1")
    assert s.nachreichen("Z2", "B1", 8000, "j2", regel="manuell")
    assert s.stimmt_nicht_zurueck("B1", "j3") is None
    assert (_offen(s), s.lese()[1]) == (["Z1"], [("Z2", "B1")])


def test_ruecknahme_stellt_eine_ganze_zuordnung_neben_einer_teilzahlung_nicht_her(tmp_path):  # #384
    s = _db(tmp_path, [t("Z1", betrag=-5000), t("Z2", betrag=-3000)], [b("B1", "80.00", nummer="RE-2026-8")],
            [("Z1", "B1", 5000, "nummer")])
    s.stimmt_nicht("B1", "falsche_zahlung", "j1")
    s.speichere({}, [("Z2", "B1", 3000, "teil")], "j2")
    assert s.stimmt_nicht_zurueck("B1", "j3") is None
    assert (_offen(s), s.lese()[1]) == (["Z1"], [("Z2", "B1")])


@pytest.mark.parametrize("brutto, wieder", [("110.00", ["Z1", "Z2"]), ("100.00", None)])
def test_ruecknahme_mehrerer_teilzahlungen_nur_wenn_alle_zusammen_passen(tmp_path, brutto, wieder):  # #384
    s, _ = _teil(tmp_path, [5000, 3000, 3000], brutto, erste=(("Z1", "B1"), ("Z2", "B1")))
    assert s.stimmt_nicht("B1", "falsche_zahlung", "j1") == ["Z1", "Z2"]
    s.speichere({}, [("Z3", "B1", 3000, "teil")], "j2")
    assert s.stimmt_nicht_zurueck("B1", "j3") == wieder
    assert _offen(s) == ([] if wieder else ["Z1", "Z2"])
    assert sum(zuordnung.lies_euro(s.pfad).values()) <= int(brutto[:-3]) * 100


def test_ruecknahme_der_teilzahlung_nicht_neben_einer_deckung(tmp_path):  # #384
    s, _ = _teil(tmp_path, [5000, 3000], exemplar=True)
    s.stimmt_nicht("B1", "falsche_zahlung", "j1")
    s.speichere({}, [("Z2", "B1", 3000, "teil")], "j2")
    db = sqlite3.connect(s.pfad)
    db.execute(zuordnung.DECKUNG)
    db.execute("INSERT INTO datev_deckung VALUES ('Z9', 'B1b', 3000, 'name', 'j', 'x')")
    db.commit()
    db.close()
    assert s.stimmt_nicht_zurueck("B1", "j3") is None
    assert _offen(s) == ["Z1"]


@pytest.mark.parametrize("dazu, wieder", [(False, ["Z1"]), (True, None)])
def test_ruecknahme_prueft_auch_die_teilzahlung_an_der_anderen_datei_von_damals(tmp_path, dazu, wieder):  # #384, Gegenprüfung F001
    s, _ = _teil(tmp_path, [5000, 3000, 3000], erste=(("Z1", "B1"), ("Z2", "B1b")), exemplar=True)
    s.stimmt_nicht("B1", "falsche_zahlung", "j1")  # B1b lag schon an Z2
    if dazu:
        s.speichere({}, [("Z3", "B1b", 3000, "teil")], "j2")
    assert s.stimmt_nicht_zurueck("B1", "j3") == wieder
    assert sum(zuordnung.lies_euro(s.pfad).values()) <= 8000


def test_ruecknahme_prueft_auch_die_andere_datei_an_einer_mitgeloesten_zahlung(tmp_path):  # #384, Gegenprüfung F004
    s, _ = _teil(tmp_path, [5000, 3000], erste=(("Z1", "B1"), ("Z2", "B1")), exemplar=True)
    assert s.stimmt_nicht("B1", "falsche_zahlung", "j1") == ["Z1", "Z2"]
    assert s.nachreichen("Z2", "B1b", 8000, "j2", regel="manuell")
    assert s.stimmt_nicht_zurueck("B1", "j3") is None
    assert (_offen(s), s.lese()[1]) == (["Z1"], [("Z2", "B1b")])


# ==== #472: ein Anhang ersetzt den bisherigen Beleg einer Zahlung (nur ergänzend, rückgängig über „Stimmt nicht“) =======

def _paare(s):
    return sorted((z["finom_id"], z["sha256"]) for z in zuordnung.lies_belegte_zahlungen(s.pfad, AB, BIS))


def test_472_ersetzen_loest_den_bisherigen_und_ordnet_den_neuen_zu_in_einem_schritt(tmp_path):
    s = _db(tmp_path, [t("Z1")], [b("MAIL"), b("PDF")], [("Z1", "MAIL", 11900, "name")])
    vorher, abgelegt = _roh(s), []
    assert s.nachreichen("Z1", "PDF", 11900, "2026-04-12T08:00:00+00:00", ablegen=lambda: abgelegt.append(1),
                         regel="manuell", ersetzt="MAIL")
    assert abgelegt == [1] and _paare(s) == [("Z1", "PDF")] and _offen(s) == []
    assert _roh(s)[:len(vorher)] == vorher  # bestehende Zeilen unverändert, nur ergänzt
    assert zuordnung.lies_ersetzt(s.pfad) == {"MAIL": {"zeit": "2026-04-12T08:00:00+00:00", "durch": "PDF"}}
    assert "MAIL" in zuordnung.lies_kein_beleg(s.pfad)  # #492: nicht mehr offen, nie im Paket, nie ein Vorschlag, auch im Lauf nicht
    assert zuordnung.lies_freie_belege(s.pfad)[0] == {}


def test_472_ersetzen_rueckgaengig_ueber_stimmt_nicht_und_ruecknahme(tmp_path):
    s = _db(tmp_path, [t("Z1")], [b("MAIL"), b("PDF")], [("Z1", "MAIL", 11900, "name")])
    assert s.nachreichen("Z1", "PDF", 11900, "j1", regel="manuell", ersetzt="MAIL")
    assert s.stimmt_nicht("PDF", "falsche_zahlung", "j2") == []  # #492: der bisherige gilt sofort wieder, nichts ist offen
    assert _paare(s) == [("Z1", "MAIL")] and _offen(s) == [] and zuordnung.lies_ersetzt(s.pfad) == {}
    assert ("Z1", "PDF") in s.gesperrt()  # der Lauf ordnet das falsche nicht wieder zu


def test_472_ersetzen_nur_wenn_der_bisherige_noch_an_der_zahlung_haengt(tmp_path):
    s = _db(tmp_path, [t("Z1"), t("Z2")], [b("MAIL"), b("PDF")], [("Z2", "MAIL", 11900, "name")])
    vorher, abgelegt = _roh(s, "einspruch"), []
    assert not s.nachreichen("Z1", "PDF", 11900, "j", ablegen=lambda: abgelegt.append(1), regel="manuell", ersetzt="MAIL")
    assert abgelegt == [] and _roh(s, "einspruch") == vorher and _paare(s) == [("Z2", "MAIL")]


def test_472_ersetzen_scheitert_das_ablegen_bleibt_alles_wie_es_war(tmp_path):
    s = _db(tmp_path, [t("Z1")], [b("MAIL"), b("PDF")], [("Z1", "MAIL", 11900, "name")])

    def kaputt():
        raise OSError("archiv")

    with pytest.raises(OSError):
        s.nachreichen("Z1", "PDF", 11900, "j", ablegen=kaputt, regel="manuell", ersetzt="MAIL")
    assert _paare(s) == [("Z1", "MAIL")] and _roh(s, "einspruch") == []


def test_472_ersetzen_ohne_zuordnung_loest_auch_nichts(tmp_path):
    # Gegenprüfung F001: gehört der Anhang schon einer anderen Zahlung, bleibt der bisherige Beleg an seiner Zahlung
    s = _db(tmp_path, [t("Z1"), t("Z2")], [b("MAIL"), b("PDF")], [("Z1", "MAIL", 11900, "name"), ("Z2", "PDF", 11900, "name")])
    assert not s.nachreichen("Z1", "PDF", 11900, "j", regel="manuell", ersetzt="MAIL")
    assert _paare(s) == [("Z1", "MAIL"), ("Z2", "PDF")] and _roh(s, "einspruch") == [] and ("Z1", "MAIL") not in s.gesperrt()


# ==== #492: ersetzte Belege zählen nicht mehr, und ein falsches Ersetzen geht ganz zurück ==============================

def _getauscht(tmp_path, *weitere):
    s = _db(tmp_path, [t("Z1"), t("Z2")], [b("MAIL"), b("PDF"), b("DRITTES")], [("Z1", "MAIL", 11900, "name"), *weitere])
    assert s.nachreichen("Z1", "PDF", 11900, "j1", regel="manuell", ersetzt="MAIL")
    return s


@pytest.mark.parametrize("grund", ["kein_beleg", "falsche_zahlung"])
def test_492_loesen_des_neuen_stellt_den_alten_her_und_ruecknahme_wieder_den_neuen(tmp_path, grund):
    s = _getauscht(tmp_path)
    vorher = _roh(s, "einspruch")
    assert s.stimmt_nicht("PDF", grund, "j2") == [] and _paare(s) == [("Z1", "MAIL")]
    assert s.stimmt_nicht_zurueck("PDF", "j3") == ["Z1"]
    assert _paare(s) == [("Z1", "PDF")] and zuordnung.lies_ersetzt(s.pfad)["MAIL"]["durch"] == "PDF"
    assert set(zuordnung.lies_kein_beleg(s.pfad)) == {"MAIL"} and s.gesperrt() == set()
    assert s.stimmt_nicht("PDF", grund, "j4") == [] and _paare(s) == [("Z1", "MAIL")]  # beliebig oft
    assert _roh(s, "einspruch")[:len(vorher)] == vorher  # nur ergänzt


def test_492_kette_geht_schrittweise_zurueck(tmp_path):
    s = _getauscht(tmp_path)
    assert s.nachreichen("Z1", "DRITTES", 11900, "j2", regel="manuell", ersetzt="PDF")
    assert set(zuordnung.lies_ersetzt(s.pfad)) == {"MAIL", "PDF"}
    assert s.stimmt_nicht("DRITTES", "falsche_zahlung", "j3") == [] and _paare(s) == [("Z1", "PDF")]
    assert s.stimmt_nicht("PDF", "falsche_zahlung", "j4") == [] and _paare(s) == [("Z1", "MAIL")]


def test_492_ersetzter_der_inzwischen_anderswo_liegt_kommt_nicht_zurueck(tmp_path):
    s = _getauscht(tmp_path)
    assert s.nachreichen("Z2", "MAIL", 11900, "j2", regel="manuell")  # von Hand anders entschieden: die Marke fällt
    assert s.stimmt_nicht("PDF", "falsche_zahlung", "j3") == ["Z1"]
    assert _paare(s) == [("Z2", "MAIL")]


def test_492_ruecknahme_nur_wenn_der_alte_noch_gilt(tmp_path):
    s = _getauscht(tmp_path)
    s.stimmt_nicht("PDF", "falsche_zahlung", "j2")
    assert s.nachreichen("Z1", "DRITTES", 11900, "j3", regel="manuell", ersetzt="MAIL")
    vorher = _roh(s, "einspruch")
    assert s.stimmt_nicht_zurueck("PDF", "j4") is None
    assert _paare(s) == [("Z1", "DRITTES")] and _roh(s, "einspruch") == vorher


def test_492_beleg_mit_weiterer_zahlung_wird_nur_hier_geloest(tmp_path):
    s = _db(tmp_path, [t("Z1", betrag=-5000), t("Z2", betrag=-6900)], [b("RATEN"), b("PDF")],
            [("Z1", "RATEN", 5000, "teil"), ("Z2", "RATEN", 6900, "teil")])
    assert s.nachreichen("Z1", "PDF", 5000, "j1", regel="manuell", ersetzt="RATEN")
    assert _paare(s) == [("Z1", "PDF"), ("Z2", "RATEN")] and zuordnung.lies_kein_beleg(s.pfad) == {}
    assert s.stimmt_nicht("PDF", "falsche_zahlung", "j2") == []
    assert _paare(s) == [("Z1", "RATEN"), ("Z2", "RATEN")]


def test_492_ersetzte_von_vorher_werden_nachgetragen(tmp_path):
    # GIVEN ein Ersetzen nach altem Stand (#472): gelöst als falsche Zahlung, im selben Augenblick neu zugeordnet
    s = _db(tmp_path, [t("Z1"), t("Z2")], [b("MAIL"), b("PDF"), b("X"), b("Y")],
            [("Z1", "MAIL", 11900, "name"), ("Z2", "X", 11900, "name")])
    assert s.stimmt_nicht("MAIL", "falsche_zahlung", "j1") and s.nachreichen("Z1", "PDF", 11900, "j1", regel="manuell")
    assert s.stimmt_nicht("X", "falsche_zahlung", "j2") and s.nachreichen("Z2", "Y", 11900, "j3", regel="manuell")  # von Hand
    assert zuordnung.lies_ersetzt(s.pfad) == {}
    # WHEN der Lauf nachträgt THEN zählt nur die Mail als ersetzt, einmal, und das Lösen stellt sie wieder her
    assert (s.ersetzungen_nachtragen("j4"), s.ersetzungen_nachtragen("j5")) == (1, 0)
    assert zuordnung.lies_ersetzt(s.pfad) == {"MAIL": {"zeit": "j4", "durch": "PDF"}}
    assert s.stimmt_nicht("PDF", "falsche_zahlung", "j6") == [] and _paare(s) == [("Z1", "MAIL"), ("Z2", "Y")]
    assert s.ersetzungen_nachtragen("j7") == 0


# Funde der Gegenprüfung: zurück kommt genau, was der Ersetzungsvorgang der gelösten Belegung ersetzt hatte ------------

GRUENDE = pytest.mark.parametrize("grund", ["kein_beleg", "falsche_zahlung"])


def _kette(tmp_path, *folge, belege=(), paare=(("Z1", "A", 11900, "manuell"),)):
    """A an Z1, dann nacheinander durch die Belege in `folge` ersetzt."""
    s = _db(tmp_path, [t("Z1"), t("Z2")], [*belege, *(b(x) for x in "ABCD" if x not in dict(belege))], list(paare))
    for nr, (alt, neu) in enumerate(zip("A" + "".join(folge), folge)):
        assert s.nachreichen("Z1", neu, 11900, f"e{nr}", regel="manuell", ersetzt=alt)
    return s


@GRUENDE
def test_492_wieder_eingesetzter_beleg_gibt_nur_den_letzten_vorgaenger_frei(tmp_path, grund):
    s = _kette(tmp_path, "B", "C", "B")
    assert s.stimmt_nicht("B", grund, "j1") == [] and _paare(s) == [("Z1", "C")]
    assert set(zuordnung.lies_ersetzt(s.pfad)) == {"A"}
    assert s.stimmt_nicht("C", grund, "j2") == [] and _paare(s) == [("Z1", "A")]  # B ist verworfen: weiter zurück
    assert s.stimmt_nicht_zurueck("C", "j3") == ["Z1"] and _paare(s) == [("Z1", "C")]
    assert s.stimmt_nicht_zurueck("B", "j4") == ["Z1"] and _paare(s) == [("Z1", "B")]
    assert set(zuordnung.lies_ersetzt(s.pfad)) == {"A", "C"}


def test_492_aelterer_vorgaenger_der_anders_entschieden_ist_haelt_den_letzten_nicht_auf(tmp_path):
    s = _kette(tmp_path, "C", "D")
    assert s.nachreichen("Z2", "A", 11900, "j1", regel="manuell") and s.stimmt_nicht("A", "falsche_zahlung", "j2") == ["Z2"]
    assert s.nachreichen("Z1", "C", 11900, "j3", regel="manuell", ersetzt="D")
    assert s.stimmt_nicht("C", "kein_beleg", "j4") == [] and _paare(s) == [("Z1", "D")]


@GRUENDE
def test_492_mail_und_datei_einzeln_geloest_stellen_den_alten_her(tmp_path, grund):
    s = _kette(tmp_path, "B")
    assert s.ergaenze_wie("B", "C", "j1") == 1
    assert s.stimmt_nicht("B", "kein_beleg", "j2") == [] and _paare(s) == [("Z1", "C")]
    assert s.stimmt_nicht("C", grund, "j3") == [] and _paare(s) == [("Z1", "A")]
    assert s.stimmt_nicht_zurueck("C", "j4") == ["Z1"] and _paare(s) == [("Z1", "C")]


def test_492_kein_zurueck_wenn_die_rechnung_inzwischen_anderswo_liegt(tmp_path):
    # GIVEN A und A2 sind dieselbe Rechnung in Fremdwährung (kein Vergleich mit dem Rechnungsbetrag)
    doppel = [(x, dataclasses.replace(b(x)[1], rechnungsnummer="R-4711", waehrung="USD")) for x in ("A", "A2")]
    s = _kette(tmp_path, "B", belege=doppel)
    assert s.nachreichen("Z2", "A2", 11900, "j1", regel="manuell")
    assert s.stimmt_nicht("B", "falsche_zahlung", "j2") == ["Z1"] and _paare(s) == [("Z2", "A2")]


def test_492_rueckgaengig_schrittweise_bis_zum_letzten_stand(tmp_path):
    s = _kette(tmp_path, "B", "C")
    assert s.stimmt_nicht("C", "falsche_zahlung", "j1") == [] and s.stimmt_nicht("B", "falsche_zahlung", "j2") == []
    assert s.stimmt_nicht_zurueck("B", "j3") == ["Z1"] and _paare(s) == [("Z1", "B")]
    assert s.stimmt_nicht_zurueck("C", "j4") == ["Z1"] and _paare(s) == [("Z1", "C")]
    assert set(zuordnung.lies_ersetzt(s.pfad)) == {"A", "B"}


@pytest.mark.parametrize("folge", [("N1", "N2"), ("N2", "N1")])
@pytest.mark.parametrize("zurueck", [("N1", "N2"), ("N2", "N1")])
def test_492_teilzahlungen_kommen_in_jeder_reihenfolge_zurueck(tmp_path, folge, zurueck):
    s = _db(tmp_path, [t("Z1", betrag=-5000), t("Z2", betrag=-6900)], [b("R"), b("N1"), b("N2")],
            [("Z1", "R", 5000, "teil"), ("Z2", "R", 6900, "teil")])
    assert s.nachreichen("Z1", "N1", 5000, "j1", regel="manuell", ersetzt="R")
    assert s.nachreichen("Z2", "N2", 6900, "j2", regel="manuell", ersetzt="R")
    for n in folge:
        assert s.stimmt_nicht(n, "falsche_zahlung", "j3") == []
    assert _paare(s) == [("Z1", "R"), ("Z2", "R")] and zuordnung.lies_ersetzt(s.pfad) == {}
    assert s.stimmt_nicht_zurueck(zurueck[0], "j4") and zuordnung.lies_ersetzt(s.pfad) == {}  # R belegt noch eine Zahlung
    assert s.stimmt_nicht_zurueck(zurueck[1], "j5")
    assert _paare(s) == [("Z1", "N1"), ("Z2", "N2")] and set(zuordnung.lies_ersetzt(s.pfad)) == {"R"}


def _alt_ersetzt(s, alt, neu, jetzt):
    assert s.stimmt_nicht(alt, "falsche_zahlung", jetzt) and s.nachreichen("Z1", neu, 11900, jetzt, regel="manuell")


def test_492_nachtrag_laesst_spaetere_entscheidungen_stehen(tmp_path):
    s = _kette(tmp_path)
    _alt_ersetzt(s, "A", "B", "j1")
    assert s.nachreichen("Z2", "A", 11900, "j2", regel="manuell") and s.stimmt_nicht("A", "falsche_zahlung", "j3") == ["Z2"]
    assert s.ersetzungen_nachtragen("j4") == 0 and zuordnung.lies_ersetzt(s.pfad) == {}


def test_492_nachtrag_erfasst_die_ganze_kette(tmp_path):
    s = _kette(tmp_path)
    _alt_ersetzt(s, "A", "B", "j1")
    _alt_ersetzt(s, "B", "C", "j2")
    assert (s.ersetzungen_nachtragen("j3"), s.ersetzungen_nachtragen("j4")) == (2, 0)
    assert {x: z["durch"] for x, z in zuordnung.lies_ersetzt(s.pfad).items()} == {"A": "B", "B": "C"}
    assert s.stimmt_nicht("C", "falsche_zahlung", "j5") == [] and _paare(s) == [("Z1", "B")]
    assert s.stimmt_nicht("B", "falsche_zahlung", "j6") == [] and _paare(s) == [("Z1", "A")]


@pytest.mark.parametrize("saat", range(150))
def test_492_zufaellige_folgen_lassen_nie_zwei_ersetzte_zugleich_gelten(tmp_path, saat):
    # Nachgebildet: je Zahlung höchstens ein Beleg; wer verworfen ist, kommt nicht von selbst zurück; ein ersetzter Beleg
    # bleibt nur ersetzt, solange die Zahlung belegt ist
    r, s = random.Random(saat), _kette(tmp_path)
    for nr in range(14):
        da = [x for f, x in _paare(s) if f == "Z1"]
        assert len(da) <= 1
        verworfen = {x for f, x in s.gesperrt() if f == "Z1"}
        if da and r.random() < .6:
            neu = r.choice([x for x in "ABCD" if x != da[0]])
            assert s.nachreichen("Z1", neu, 11900, f"n{nr}", regel="manuell", ersetzt=da[0])
            assert _paare(s) == [("Z1", neu)] and da[0] in zuordnung.lies_ersetzt(s.pfad)
        elif da:
            s.stimmt_nicht(da[0], "falsche_zahlung", f"l{nr}")
            nun = [x for _, x in _paare(s)]
            assert not set(nun) & (verworfen | set(da)) and (nun or zuordnung.lies_ersetzt(s.pfad) == {})
            if r.random() < .5:
                assert s.stimmt_nicht_zurueck(da[0], f"z{nr}") == ["Z1"] and _paare(s) == [("Z1", da[0])]
        else:
            assert s.nachreichen("Z1", r.choice("ABCD"), 11900, f"o{nr}", regel="manuell")
