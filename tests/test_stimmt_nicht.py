"""#375: „Stimmt nicht“ (kein Beleg, falsche Zahlung): nur ergänzende Einträge, wirksam beim Lesen."""
from __future__ import annotations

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
