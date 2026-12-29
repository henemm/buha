"""Zuordnung Zahlung ↔ Beleg (#19): Regeln (AC-1 bis AC-6) und Zwischenstand (AC-9). Alle Daten erfunden."""

import sqlite3
import stat
from decimal import Decimal

import pytest

from belege import zuordnung
from belege.auslesen import Angaben
from belege.zuordnung import ordne_zu


def t(fid: str, betrag: int = -11900, datum: str = "2026-04-10T09:00:00+00:00", gegen: str = "Beispiel Software GmbH",
      zweck: str = "", status: str = "Completed", waehrung: str = "EUR") -> dict:
    return {"finom_id": fid, "datum": datum, "betrag": betrag, "waehrung": waehrung, "status": status,
            "gegenpartei": gegen, "zweck": zweck}


def b(sha: str, brutto: str | None = "119.00", datum: str | None = "2026-04-03", aussteller: str = "Beispiel Software GmbH",
      art: str = "rechnung", waehrung: str = "EUR", nummer: str | None = None, leistungsdatum: str | None = None,
      empfaenger: str | None = None):
    return sha, Angaben(quelle="xml", art=art, empfaenger=empfaenger, brutto=None if brutto is None else Decimal(brutto), datum=datum,
                        leistungsdatum=leistungsdatum, aussteller=aussteller, waehrung=waehrung, rechnungsnummer=nummer)


def test_ac1_eindeutiges_paar_ueber_namen():
    assert ordne_zu([t("T1")], [b("B1")], set()) == [("T1", "B1", 11900, "name")]


def test_ac1_leistungsdatum_als_ersatz():
    assert ordne_zu([t("T1")], [b("B1", datum=None, leistungsdatum="2026-04-03")], set()) == [("T1", "B1", 11900, "name")]


def test_ac2_mehrdeutig_bleibt_offen():
    assert ordne_zu([t("T1")], [b("B1"), b("B2", datum="2026-04-05")], set()) == []
    assert ordne_zu([t("T1"), t("T2", datum="2026-04-12T09:00:00+00:00")], [b("B1")], set()) == []


def test_ac3_ohne_gemeinsames_namenswort_offen_mit_nummer_paar():
    fremd = dict(gegen="Zahlungsdienst Nord", zweck="Lastschrift Abo")
    assert ordne_zu([t("T1", **fremd)], [b("B1", nummer="ERF-2026-0815")], set()) == []
    mit_nummer = dict(gegen="Zahlungsdienst Nord", zweck="Lastschrift ERF20260815 Abo")
    assert ordne_zu([t("T1", **mit_nummer)], [b("B1", nummer="ERF-2026-0815")], set()) == [("T1", "B1", 11900, "nummer")]


def test_ac3_name_im_verwendungszweck_und_nummer_zu_kurz():
    assert ordne_zu([t("T1", gegen="Zahlungsdienst Nord", zweck="Beispiel Abo")], [b("B1")], set()) == [
        ("T1", "B1", 11900, "name")]
    kurz = dict(gegen="Zahlungsdienst Nord", zweck="Lastschrift 815")
    assert ordne_zu([t("T1", **kurz)], [b("B1", nummer="815")], set()) == []


def test_ac4_grenzen_und_ausschluesse():
    assert ordne_zu([t("T1")], [b("B1", datum="2026-04-18")], set()) == [("T1", "B1", 11900, "frueh")]  # 8 Tage davor (#75)
    assert ordne_zu([t("T1")], [b("B1", datum="2026-06-10")], set()) == []  # 61 Tage davor
    assert ordne_zu([t("T1")], [b("B1", datum="2026-04-17")], set()) == [("T1", "B1", 11900, "name")]  # 7 Tage davor
    assert ordne_zu([t("T1")], [b("B1", datum="2026-02-08")], set()) == []  # 61 Tage danach
    assert ordne_zu([t("T1")], [b("B1", datum="2026-02-09")], set()) == [("T1", "B1", 11900, "name")]  # 60 Tage danach
    assert ordne_zu([t("T1", status="ToPay")], [b("B1")], set()) == []
    assert ordne_zu([t("T1")], [b("B1", brutto=None)], set()) == []
    assert ordne_zu([t("T1")], [b("B1", waehrung="GBP")], set()) == []  # #145: Währung ohne Kursband
    assert ordne_zu([t("T1", waehrung="USD")], [b("B1")], set()) == []
    assert ordne_zu([t("T1")], [b("B1", brutto="119.01")], set()) == []
    assert ordne_zu([t("T1")], [b("B1", datum=None)], set()) == []


def test_ac5_richtung():
    rein = t("T1", betrag=11900)
    raus = t("T2", betrag=-5000, gegen="Andere Firma")
    belege = [b("G1", art="gutschrift"), b("G2", brutto="50.00", art="gutschrift", aussteller="Andere Firma")]
    assert ordne_zu([rein, raus], belege, set()) == [("T1", "G1", 11900, "name")]
    assert ordne_zu([t("T3", betrag=11900)], [b("R1")], set()) == [("T3", "R1", 11900, "name")]  # Ausgangsrechnung


def test_74_eingang_vom_kunden_findet_die_eigene_ausgangsrechnung_ueber_den_empfaenger():
    eingang = t("T1", betrag=50000, gegen="Musterkunde GmbH")
    rechnung = b("R1", brutto="500.00", aussteller="Eigene Firma GmbH", empfaenger="Musterkunde GmbH")
    assert ordne_zu([eingang], [rechnung], set()) == [("T1", "R1", 50000, "name")]
    ausgang = t("T2", betrag=-50000, gegen="Musterkunde GmbH")  # Zahlung raus: Empfänger zählt nicht
    assert ordne_zu([ausgang], [rechnung], set()) == []


def test_103_doppelt_abgelegte_rechnung_zaehlt_als_ein_beleg():
    eingang = t("T1", betrag=50000, gegen="Musterkunde GmbH")
    zwei = [b(s, brutto="500.00", aussteller="Eigene Firma GmbH", empfaenger="Musterkunde GmbH", nummer="R-1") for s in ("R1b", "R1a")]
    assert ordne_zu([eingang], zwei, set()) == [("T1", "R1a", 50000, "name")]  # die kleinere Kennung vertritt beide
    assert ordne_zu([eingang], zwei, {"R1a"}) == []  # ist eine Datei schon zugeordnet, ist die Rechnung vergeben
    andere = [zwei[0], b("R2", brutto="500.00", aussteller="Eigene Firma GmbH", empfaenger="Musterkunde GmbH", nummer="R-2")]
    assert ordne_zu([eingang], andere, set()) == []  # verschiedene Nummern bleiben zwei Belege
    ohne = [b(s, brutto="500.00", aussteller="Eigene Firma GmbH", empfaenger="Musterkunde GmbH") for s in ("X1", "X2")]
    assert ordne_zu([eingang], ohne, set()) == []  # ohne Nummer ist nicht sicher, dass es dieselbe Rechnung ist


def test_ac6_vergebene_zaehlen_nicht_und_reihenfolge_egal():
    assert ordne_zu([t("T1")], [b("B1"), b("B2")], {"B1"}) == [("T1", "B2", 11900, "name")]
    assert ordne_zu([t("T1"), t("T2")], [b("B1")], {"T1"}) == [("T2", "B1", 11900, "name")]
    assert ordne_zu([t("T1")], [b("B1")], {"T1"}) == []
    assert ordne_zu([t("T1")], [b("B1")], {"B1"}) == []
    tr = [t("T1"), t("T2", betrag=-5000, gegen="Andere Firma"), t("T3", betrag=-700, gegen="Dritte Stelle")]
    be = [b("B1"), b("B2", brutto="50.00", aussteller="Andere Firma"), b("B3", brutto="7.00", aussteller="Dritte Stelle"),
          b("B4", brutto="7.00", aussteller="Dritte Stelle")]
    vorwaerts = ordne_zu(tr, be, set())
    assert vorwaerts == [("T1", "B1", 11900, "name"), ("T2", "B2", 5000, "name")]
    assert ordne_zu(tr[::-1], be[::-1], set()) == vorwaerts


def test_ac9_speicher_zwischenstand_und_rechte(tmp_path):
    pfad = tmp_path / "daten" / "bewegungen.sqlite"
    s = zuordnung.Speicher(pfad)
    assert stat.S_IMODE(pfad.stat().st_mode) == 0o600
    assert s.lese() == ([], [], {})  # ohne Tabelle transaktion
    s.speichere({"B1": b("B1")[1]}, [("T1", "B1", 11900, "name")], "2026-04-11T05:17:00+00:00")
    _, paare, zwischen = s.lese()
    assert paare == [("T1", "B1")]
    assert zwischen["B1"].brutto == Decimal("119.00") and zwischen["B1"].aussteller == "Beispiel Software GmbH"
    db = sqlite3.connect(pfad)
    assert db.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    zeile = db.execute("SELECT betrag, regel, programm FROM zuordnung").fetchone()
    assert zeile == (11900, "name", zuordnung.PROGRAMM)
    db.execute("UPDATE beleg_angaben SET programm = 'belege 0.0.0'")
    db.commit()
    db.close()
    assert s.lese()[2] == {}  # andere Version: neu auslesen


def test_f001_kaputter_zwischenstand_gilt_als_fehlend(tmp_path):
    s = zuordnung.Speicher(tmp_path / "bewegungen.sqlite")
    s.speichere({"B1": b("B1")[1], "B2": b("B2")[1], "B3": b("B3")[1]}, [], "2026-04-11T05:17:00+00:00")
    db = sqlite3.connect(tmp_path / "bewegungen.sqlite")
    db.execute("UPDATE beleg_angaben SET angaben = '{kaputt' WHERE sha256 = 'B1'")
    db.execute("""UPDATE beleg_angaben SET angaben = '{"brutto": "x"}' WHERE sha256 = 'B2'""")
    db.commit()
    db.close()
    assert set(s.lese()[2]) == {"B3"}
    s.speichere({"B1": b("B1")[1], "B2": b("B2")[1]}, [], "2026-04-12T05:17:00+00:00")  # beim Speichern ersetzt
    assert set(s.lese()[2]) == {"B1", "B2", "B3"}


def test_f002_betrag_null_bildet_kein_paar():
    assert ordne_zu([t("T1", betrag=0)], [b("B1", brutto="0.00")], set()) == []
    assert ordne_zu([t("T1", betrag=0)], [b("B1", brutto="0")], set()) == []


# ==== #84: Zahlungen ohne Beleg ===================================================================================

def _zahlungen_db(tmp_path, zugeordnet=("Z-ZUGEORDNET",)):
    from conftest import zahlung, zahlungen_anlegen

    pfad = tmp_path / "daten" / "bewegungen.sqlite"
    zahlungen_anlegen(pfad, [
        zahlung("Z-NEU", "2026-11-30", -490, "Beispielbank AG", "Kontoführung November"),
        zahlung("Z-ALT", "2026-11-28", 250000, "Beispiel Kunde GmbH", "Rechnung 77"),
        zahlung("Z-ZUGEORDNET", "2026-11-20", -11900),
        zahlung("Z-VORHER", "2026-09-30", -1000),
        zahlung("Z-JUNG", "2026-12-20", -2000),
        zahlung("Z-PENDING", "2026-11-25", -3000, status="Pending"),
        zahlung("Z-USD", "2026-11-25", -3000, waehrung="USD"),
        zahlung("Z-NULL", "2026-11-25", 0),
    ], zugeordnet)
    return pfad


def test_84_ac1_offene_zahlungen_genau_die_zwei_neueste_zuerst_ohne_iban(tmp_path):
    s = zuordnung.Speicher(_zahlungen_db(tmp_path))
    offen = s.offene_zahlungen("2026-10-01", "2026-12-16")
    assert offen == [
        {"finom_id": "Z-NEU", "datum": "2026-11-30", "betrag": -490, "gegenpartei": "Beispielbank AG",
         "zweck": "Kontoführung November"},
        {"finom_id": "Z-ALT", "datum": "2026-11-28", "betrag": 250000, "gegenpartei": "Beispiel Kunde GmbH",
         "zweck": "Rechnung 77"}]


def test_84_ac1_grenzen_ab_und_bis_gelten_beide_einschliesslich(tmp_path):
    s = zuordnung.Speicher(_zahlungen_db(tmp_path))
    assert [z["finom_id"] for z in s.offene_zahlungen("2026-11-30", "2026-11-30")] == ["Z-NEU"]
    assert s.offene_zahlungen("2026-12-01", "2026-12-31")[0]["finom_id"] == "Z-JUNG"
    assert s.offene_zahlungen("2026-11-29", "2026-11-29") == []


def test_84_ac1_gleiches_datum_sortiert_nach_finom_id(tmp_path):
    from conftest import zahlung, zahlungen_anlegen

    pfad = tmp_path / "bewegungen.sqlite"
    zahlungen_anlegen(pfad, [zahlung("B", "2026-11-30", -1), zahlung("A", "2026-11-30", -2), zahlung("C", "2026-12-01", -3)])
    assert [z["finom_id"] for z in zuordnung.Speicher(pfad).offene_zahlungen("2026-01-01", "2026-12-31")] == ["C", "A", "B"]


def test_84_ac1_ohne_datei_oder_tabelle_leer_und_lesen_legt_nichts_an(tmp_path):
    pfad = tmp_path / "daten" / "bewegungen.sqlite"
    assert zuordnung.lies_offene_zahlungen(pfad, "2026-01-01", "2026-12-31") == []
    assert not pfad.exists() and not pfad.parent.exists()
    pfad.parent.mkdir()
    db = sqlite3.connect(pfad)
    db.execute("CREATE TABLE andere (x)")
    db.commit()
    db.close()
    assert zuordnung.lies_offene_zahlungen(pfad, "2026-01-01", "2026-12-31") == []
    db = sqlite3.connect(pfad)
    tabellen = {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    db.close()
    assert tabellen == {"andere"}  # kein Anlegen von ohne_beleg, zuordnung, transaktion beim Lesen


def test_84_ac1_lesen_aendert_die_datei_nicht(tmp_path):
    pfad = _zahlungen_db(tmp_path)
    vorher = pfad.read_bytes()
    zuordnung.lies_offene_zahlungen(pfad, "2026-01-01", "2026-12-31")
    assert pfad.read_bytes() == vorher


def test_84_ac2_kein_beleg_verbirgt_die_zahlung_und_zurueck_holt_sie(tmp_path):
    pfad = _zahlungen_db(tmp_path)
    s = zuordnung.Speicher(pfad)
    db = sqlite3.connect(pfad)
    vorher = [db.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall() for t in ("transaktion", "zuordnung")]
    db.close()
    assert s.kein_beleg("Z-NEU", "Bankgebühr", "2026-12-23T08:00:00+00:00") is True
    assert [z["finom_id"] for z in s.offene_zahlungen("2026-10-01", "2026-12-16")] == ["Z-ALT"]
    db = sqlite3.connect(pfad)
    assert db.execute("SELECT finom_id, grund, zeitpunkt, programm FROM ohne_beleg").fetchall() == [
        ("Z-NEU", "Bankgebühr", "2026-12-23T08:00:00+00:00", zuordnung.PROGRAMM)]
    assert [db.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall() for t in ("transaktion", "zuordnung")] == vorher
    db.close()
    assert s.kein_beleg("Z-NEU", "Anderer", "2026-12-23T09:00:00+00:00") is False  # schon eingetragen: nichts geändert
    assert s.zurueck("Z-NEU") is True and s.zurueck("Z-NEU") is False
    assert [z["finom_id"] for z in s.offene_zahlungen("2026-10-01", "2026-12-16")] == ["Z-NEU", "Z-ALT"]


def test_84_ac2_beschreiben_nur_mit_eigener_tabelle_und_wal_bleibt(tmp_path):
    pfad = _zahlungen_db(tmp_path)
    zuordnung.Speicher(pfad).kein_beleg("Z-NEU", "Bankgebühr", "2026-12-23T08:00:00+00:00")
    db = sqlite3.connect(pfad)
    assert db.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert "ohne_beleg" in {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    db.close()


def test_84_config_zuordnung_ab_datum_oder_fehlt(tmp_path):
    import pytest

    from belege import config

    pfad = tmp_path / "config.toml"
    pfad.write_text('[archiv]\ntyp = "lokal"\n', encoding="utf-8")
    assert config.lade(pfad).zuordnung_ab is None  # ohne Eintrag: keine Zahlungen ohne Beleg
    pfad.write_text('[zuordnung]\nab = "2026-10-01"\n', encoding="utf-8")
    assert config.lade(pfad).zuordnung_ab == "2026-10-01"
    pfad.write_text("[zuordnung]\nab = 2026-10-01\n", encoding="utf-8")  # TOML-Datum ohne Anführungszeichen
    assert config.lade(pfad).zuordnung_ab == "2026-10-01"
    for falsch in ('"morgen"', '"01.10.2026"', "5"):
        pfad.write_text(f"[zuordnung]\nab = {falsch}\n", encoding="utf-8")
        with pytest.raises(ValueError, match="zuordnung.ab"):
            config.lade(pfad)


def test_99_ac6_kein_beleg_schreibt_nicht_wenn_der_lauf_inzwischen_zugeordnet_hat(tmp_path):
    pfad = _zahlungen_db(tmp_path, zugeordnet=("Z-ZUGEORDNET", "Z-NEU"))  # der Lauf war zwischen Prüfung und Schreiben
    s = zuordnung.Speicher(pfad)
    assert s.kein_beleg("Z-NEU", "Bankgebühr", "2026-12-23T08:00:00+00:00") is False
    db = sqlite3.connect(pfad)
    assert db.execute("SELECT finom_id FROM ohne_beleg").fetchall() == []
    db.close()
    assert s.kein_beleg("Z-ALT", "Bankgebühr", "2026-12-23T08:00:00+00:00") is True  # ohne Zuordnung wie bisher


# ==== #108: Zahlungen ohne Beleg eines Quartals =====================================================================

def test_108_ac9_lies_ohne_beleg_nur_das_quartal_mit_grund_und_zeitpunkt(tmp_path):
    from conftest import zahlung, zahlungen_anlegen

    pfad = tmp_path / "bewegungen.sqlite"
    zahlungen_anlegen(pfad, [
        zahlung("Z-SEPTEMBER", "2026-09-30", -1000, "Beispielbank AG", "Kontoführung September"),
        zahlung("Z-SILVESTER", "2026-12-31", -1500, "Beispiel Versicherung AG", "Beitrag 4/2026"),
        zahlung("Z-OKTOBER", "2026-10-01", 125000, "Beispiel Kunde GmbH", "Erstattung"),
        zahlung("Z-ZUGEORDNET", "2026-11-20", -11900),
        zahlung("Z-OHNE-EINTRAG", "2026-11-21", -2000),
    ], ("Z-ZUGEORDNET",))
    s = zuordnung.Speicher(pfad)
    for fid, grund, zeit in (("Z-SEPTEMBER", "Bankgebühr", "2026-10-02T08:00:00+00:00"),
                             ("Z-SILVESTER", "Versicherung ohne Rechnung", "2027-01-02T08:00:00+00:00"),
                             ("Z-OKTOBER", "Erstattung ohne Rechnung", "2026-10-05T08:00:00+00:00")):
        assert s.kein_beleg(fid, grund, zeit)
    vorher = pfad.read_bytes()

    assert zuordnung.lies_ohne_beleg(pfad, "2026-10-01", "2026-12-31") == [
        {"finom_id": "Z-OKTOBER", "datum": "2026-10-01", "betrag": 125000, "gegenpartei": "Beispiel Kunde GmbH",
         "zweck": "Erstattung", "grund": "Erstattung ohne Rechnung", "zeitpunkt": "2026-10-05T08:00:00+00:00",
         "hinweis": ""},  # #205: ohne übernommenen Hinweis leer
        {"finom_id": "Z-SILVESTER", "datum": "2026-12-31", "betrag": -1500, "gegenpartei": "Beispiel Versicherung AG",
         "zweck": "Beitrag 4/2026", "grund": "Versicherung ohne Rechnung", "zeitpunkt": "2027-01-02T08:00:00+00:00",
         "hinweis": ""}]
    assert pfad.read_bytes() == vorher


def test_108_ac9_lies_ohne_beleg_ohne_datei_oder_tabelle_leer_und_legt_nichts_an(tmp_path):
    from conftest import zahlung, zahlungen_anlegen

    pfad = tmp_path / "daten" / "bewegungen.sqlite"
    assert zuordnung.lies_ohne_beleg(pfad, "2026-10-01", "2026-12-31") == []
    assert not pfad.exists() and not pfad.parent.exists()

    zahlungen_anlegen(pfad, [zahlung("Z-1", "2026-11-01", -100)])  # nur transaktion, keine Tabelle ohne_beleg
    tabellen = "SELECT name FROM sqlite_master WHERE type = 'table'"
    db = sqlite3.connect(pfad)
    vorher = {z[0] for z in db.execute(tabellen)}
    db.close()
    assert "ohne_beleg" not in vorher
    assert zuordnung.lies_ohne_beleg(pfad, "2026-10-01", "2026-12-31") == []
    db = sqlite3.connect(pfad)
    assert {z[0] for z in db.execute(tabellen)} == vorher
    db.close()


# ==== #85: Beleg nachreichen ======================================================================================

def _zeilen(pfad):
    db = sqlite3.connect(pfad)
    try:
        return db.execute("SELECT finom_id, sha256, betrag, regel, zeitpunkt FROM zuordnung ORDER BY 1, 2").fetchall()
    finally:
        db.close()


def test_85_nachreichen_fuegt_eine_zeile_mit_regel_nachgereicht_ein(tmp_path):
    s = zuordnung.Speicher(tmp_path / "bewegungen.sqlite")
    assert s.nachreichen("Z1", "S1", 4990, "2026-12-23T08:00:00+00:00") is True
    assert _zeilen(s.pfad) == [("Z1", "S1", 4990, "nachgereicht", "2026-12-23T08:00:00+00:00")]


def test_85_nachreichen_nie_fuer_zugeordnete_oder_kein_beleg_noetig(tmp_path):
    s = zuordnung.Speicher(tmp_path / "bewegungen.sqlite")
    s.speichere({}, [("Z1", "S1", 1, "name")], "2026-12-01T05:17:00+00:00")
    s.kein_beleg("Z2", "Bankgebühr", "2026-12-01T05:17:00+00:00")
    vorher = _zeilen(s.pfad)
    assert s.nachreichen("Z1", "S9", 1, "2026-12-23T08:00:00+00:00") is False
    assert s.nachreichen("Z2", "S9", 2, "2026-12-23T08:00:00+00:00") is False
    assert _zeilen(s.pfad) == vorher


def test_85_nachreichen_nie_mit_einer_datei_einer_anderen_zahlung(tmp_path):
    s = zuordnung.Speicher(tmp_path / "bewegungen.sqlite")
    assert s.nachreichen("Z1", "S1", 1, "2026-12-23T08:00:00+00:00") is True
    assert s.nachreichen("Z2", "S1", 2, "2026-12-23T08:00:00+00:00") is False
    assert s.nachreichen("Z1", "S1", 1, "2026-12-23T09:00:00+00:00") is False  # zweites Mal: nichts geändert
    assert _zeilen(s.pfad) == [("Z1", "S1", 1, "nachgereicht", "2026-12-23T08:00:00+00:00")]
    assert s.vergeben("S1") is True and s.vergeben("S2") is False


# ==== #113: Härtungen „Beleg nachreichen“ (F001: Schritt `ablegen` in derselben Schreib-Transaktion) ==================

def test_113_f001_scheiterndes_ablegen_rollt_die_zeile_zurueck_und_gibt_den_fehler_weiter(tmp_path):
    # GIVEN eine offene Zahlung und ein Schritt `ablegen`, der scheitert (Archiv nicht erreichbar)
    # WHEN der Beleg nachgereicht wird
    # THEN geht der Fehler an den Aufrufer, und in `zuordnung` steht keine Zeile
    import pytest

    s = zuordnung.Speicher(tmp_path / "bewegungen.sqlite")
    aufrufe = []

    def ablegen():
        aufrufe.append(_zeilen(s.pfad))  # von außen: die neue Zeile ist noch nicht festgeschrieben
        raise OSError("Archiv nicht erreichbar")

    with pytest.raises(OSError, match="Archiv nicht erreichbar"):
        s.nachreichen("Z1", "S1", 4990, "2026-12-23T08:00:00+00:00", ablegen=ablegen)
    assert aufrufe == [[]]
    assert _zeilen(s.pfad) == []
    assert s.nachreichen("Z1", "S1", 4990, "2026-12-23T09:00:00+00:00", ablegen=lambda: None) is True  # danach geht es


def test_113_f001_abgewiesene_zuordnung_ruft_ablegen_nicht_auf(tmp_path):
    # GIVEN Z1 schon zugeordnet, Z2 „Kein Beleg nötig“, Datei S3 gehört schon Z3
    # WHEN zu diesen Fällen nachgereicht wird
    # THEN wird nichts zugeordnet und `ablegen` nie aufgerufen; bei Z4 (offen) genau einmal
    s = zuordnung.Speicher(tmp_path / "bewegungen.sqlite")
    s.speichere({}, [("Z1", "S1", 1, "name")], "2026-12-01T05:17:00+00:00")
    s.kein_beleg("Z2", "Bankgebühr", "2026-12-01T05:17:00+00:00")
    assert s.nachreichen("Z3", "S3", 3, "2026-12-01T06:00:00+00:00") is True
    vorher = _zeilen(s.pfad)
    aufrufe = []
    for fid, sha in (("Z1", "S9"), ("Z2", "S9"), ("Z4", "S3")):
        assert s.nachreichen(fid, sha, 1, "2026-12-23T08:00:00+00:00", ablegen=lambda: aufrufe.append(1)) is False
    assert aufrufe == [] and _zeilen(s.pfad) == vorher
    assert s.nachreichen("Z4", "S4", 4, "2026-12-23T08:00:00+00:00", ablegen=lambda: aufrufe.append(1)) is True
    assert aufrufe == [1]


# ==== #145: Sonderfall Fremdwährung (Spec docs/specs/fast/sonderfall-fremdwaehrung.md), alle Daten erfunden ==========

def _usd(sha="U1", brutto="20.00", datum="2026-04-10"):
    return b(sha, brutto=brutto, datum=datum, aussteller="Example Cloud Inc.", waehrung="USD")


def _karte(fid="K1", betrag=-1855, tag="2026-04-10"):
    return t(fid, betrag=betrag, datum=tag + "T09:00:00+00:00", gegen="EXAMPLE CLOUD")


def test_145_ac1_usd_beleg_mit_kartenzahlung_im_kursband():
    """AC-1: USD 20.00 und −18,55 € am Belegtag an „EXAMPLE CLOUD“: genau ein Paar, 1855 Cent, Regel „name“."""
    assert ordne_zu([_karte()], [_usd()], set()) == [("K1", "U1", 1855, "name")]


def test_145_ac2_ausserhalb_kursband_oder_fenster_kein_paar():
    """AC-2: außerhalb des Kursbands (0,80–1,05 € je USD) oder mehr als 10 Tage danach: kein Paar."""
    assert ordne_zu([_karte(betrag=-2500)], [_usd()], set()) == []
    assert ordne_zu([_karte(betrag=-1600)], [_usd()], set()) == [("K1", "U1", 1600, "name")]  # untere Grenze
    assert ordne_zu([_karte(betrag=-1599)], [_usd()], set()) == []
    assert ordne_zu([_karte(betrag=-2100)], [_usd()], set()) == [("K1", "U1", 2100, "name")]  # obere Grenze
    assert ordne_zu([_karte(betrag=-2101)], [_usd()], set()) == []
    assert ordne_zu([_karte(tag="2026-04-20")], [_usd()], set()) == [("K1", "U1", 1855, "name")]  # 10 Tage danach
    assert ordne_zu([_karte(tag="2026-04-21")], [_usd()], set()) == []  # 11 Tage danach
    assert ordne_zu([_karte(tag="2026-04-03")], [_usd()], set()) == [("K1", "U1", 1855, "name")]  # 7 Tage davor
    assert ordne_zu([_karte(tag="2026-04-02")], [_usd()], set()) == []  # 8 Tage davor


def test_145_ac2_mehrdeutig_im_kursband_kein_paar():
    """Zwei USD-Belege, deren Band dieselbe Zahlung trifft: kein Paar (nur eindeutige Paare)."""
    assert ordne_zu([_karte()], [_usd("U1"), _usd("U2", brutto="21.00")], set()) == []


def test_145_ac6_eur_und_ohne_waehrung_exakt_und_fremde_waehrung_ohne_kurs_nie():
    """AC-6: EUR exakt wie vorher; Belege ohne Währung, eine Währung ohne Kursband und Zahlungen in USD nie."""
    assert ordne_zu([t("T1", betrag=-11800)], [b("B1")], set()) == []  # EUR: kein Band
    assert ordne_zu([t("T1")], [b("B1", datum="2026-02-09")], set()) == [("T1", "B1", 11900, "name")]  # 60 Tage
    assert ordne_zu([t("T1")], [b("B1", waehrung=None)], set()) == []  # ohne Währung: wie vorher kein Paar
    assert ordne_zu([t("T1")], [b("B1", waehrung="GBP")], set()) == []
    assert ordne_zu([t("T1", betrag=-2000, waehrung="USD")], [_usd()], set()) == []


def test_137_zahlungsdienst_im_kursband_verdraengt_namenstreffer_nicht():
    """#137: Fremdwährung hat keinen exakten Betrag; eine Zahlung an einen Zahlungsdienst, die nur im Kursband liegt,
    ist kein Kandidat und macht den Namenstreffer am Belegtag nicht mehrdeutig. Alle Daten erfunden."""
    dienst = t("P1", betrag=-1900, datum="2026-04-08T09:00:00+00:00", gegen="PAYONE GmbH")
    assert ordne_zu([_karte(), dienst], [_usd()], set()) == [("K1", "U1", 1855, "name")]
    assert ordne_zu([dienst], [_usd()], set()) == []
    eur = t("P2", gegen="PayPal *BEISPIELOPTIK", zweck="Kauf")  # EUR wie #73: Betrag und Zeit genügen weiter
    assert ordne_zu([eur], [b("B1", aussteller="Optik Beispiel GmbH")], set()) == [("P2", "B1", 11900, "zahlungsdienst")]


def test_145_lies_euro_summiert_je_beleg_auch_nachgereicht_und_mehrere_zeilen(tmp_path):
    """lies_euro: SHA-256 -> Summe von zuordnung.betrag in Cent, auch Regel „nachgereicht“ und mehrere Zeilen je Beleg."""
    s = zuordnung.Speicher(tmp_path / "bewegungen.sqlite")
    s.speichere({}, [("Z1", "S1", 1855, "name"), ("Z2", "S2", 1000, "name"), ("Z3", "S2", 500, "name")],
                "2026-12-01T05:17:00+00:00")
    assert s.nachreichen("Z4", "S3", 4990, "2026-12-23T08:00:00+00:00")
    assert zuordnung.lies_euro(s.pfad) == {"S1": 1855, "S2": 1500, "S3": 4990}


def test_145_lies_euro_ohne_datei_oder_tabelle_leer_und_legt_nichts_an(tmp_path):
    pfad = tmp_path / "bewegungen.sqlite"
    assert zuordnung.lies_euro(pfad) == {} and not pfad.exists()
    sqlite3.connect(pfad).close()
    assert zuordnung.lies_euro(pfad) == {}
    db = sqlite3.connect(pfad)
    assert db.execute("SELECT count(*) FROM sqlite_master").fetchone() == (0,)
    db.close()


# ==== #140: Sammelzahlung und Teilzahlung ==========================================================================

def _sammel(transaktionen, belege, vergeben=frozenset()):
    return sorted(zuordnung.ordne_sammel_zu(transaktionen, belege, set(vergeben)))


def _teil(transaktionen, belege, vergeben=frozenset(), teile=None):
    return sorted(zuordnung.ordne_teil_zu(transaktionen, belege, set(vergeben), dict(teile or {})))


def _zwei_rechnungen():
    return [b("B1", brutto="30.00", nummer="R-1001", datum="2026-04-01"),
            b("B2", brutto="20.00", nummer="R-1002", datum="2026-04-02")]


def test_140_ac1_sammelzahlung_ueber_nummern():
    # GIVEN R-1001 (30,00 €) und R-1002 (20,00 €) desselben Ausstellers, eine Zahlung -50,00 € mit beiden Nummern
    # WHEN ordne_sammel_zu läuft
    # THEN genau zwei Zeilen mit Regel sammel-nummer und Beträgen 3000 und 2000
    zahlung = t("T1", betrag=-5000, gegen="Zahlungsdienst Nord", zweck="Rechnungen R-1001 und R-1002")
    assert _sammel([zahlung], _zwei_rechnungen()) == [("T1", "B1", 3000, "sammel-nummer"),
                                                      ("T1", "B2", 2000, "sammel-nummer")]


def test_140_ac1_sammelzahlung_mit_nummern_und_namen_bleibt_sammel_nummer():
    zahlung = t("T1", betrag=-5000, zweck="R-1001 R-1002")  # Gegenpartei nennt zusätzlich den Aussteller
    assert _sammel([zahlung], _zwei_rechnungen()) == [("T1", "B1", 3000, "sammel-nummer"),
                                                      ("T1", "B2", 2000, "sammel-nummer")]


def test_140_ac2_sammelzahlung_ueber_namen():
    # GIVEN dieselben Rechnungen, Zahlung -50,00 € ohne Nummer, aber mit dem Namen des Ausstellers
    # WHEN ordne_sammel_zu läuft
    # THEN zwei Zeilen mit Regel sammel-name
    zahlung = t("T1", betrag=-5000, zweck="Sammelüberweisung April")
    assert _sammel([zahlung], _zwei_rechnungen()) == [("T1", "B1", 3000, "sammel-name"), ("T1", "B2", 2000, "sammel-name")]


def test_140_ac2_name_im_zweck_genuegt():
    zahlung = t("T1", betrag=-5000, gegen="Zahlungsdienst Nord", zweck="Beispiel April")
    assert _sammel([zahlung], _zwei_rechnungen()) == [("T1", "B1", 3000, "sammel-name"), ("T1", "B2", 2000, "sammel-name")]


def _drei_rechnungen():
    return [b("B1", brutto="30.00", nummer="R-1001", datum="2026-04-01"),
            b("B2", brutto="20.00", nummer="R-1002", datum="2026-04-02"),
            b("B3", brutto="20.00", nummer="R-1003", datum="2026-04-03")]


def test_140_ac3_zwei_kombinationen_nur_mit_namen_bleibt_offen():
    # GIVEN Rechnungen 30 €, 20 €, 20 € desselben Ausstellers, Zahlung -50 € nur mit Namen
    # WHEN ordne_sammel_zu läuft
    # THEN keine Zeile (zwei Kombinationen)
    assert _sammel([t("T1", betrag=-5000, zweck="Sammelüberweisung")], _drei_rechnungen()) == []


def test_140_ac3_nummern_entscheiden_zwischen_kombinationen():
    # GIVEN dieselben drei Rechnungen, der Zweck nennt R-1001 (30 €) und R-1002 (20 €)
    # WHEN ordne_sammel_zu läuft
    # THEN genau diese Kombination mit Regel sammel-nummer
    zahlung = t("T1", betrag=-5000, zweck="R-1001 R-1002")
    assert _sammel([zahlung], _drei_rechnungen()) == [("T1", "B1", 3000, "sammel-nummer"),
                                                      ("T1", "B2", 2000, "sammel-nummer")]
    ohne_namen = t("T1", betrag=-5000, gegen="Zahlungsdienst Nord", zweck="R-1001 R-1002")
    assert _sammel([ohne_namen], _drei_rechnungen()) == [("T1", "B1", 3000, "sammel-nummer"),
                                                         ("T1", "B2", 2000, "sammel-nummer")]


def test_140_ac4_zwei_aussteller_ergeben_keine_sammelzahlung():
    # GIVEN die Summe geht nur über Rechnungen zweier verschiedener Aussteller auf
    # WHEN ordne_sammel_zu läuft
    # THEN keine Zeile
    belege = [b("B1", brutto="30.00", nummer="R-1001", datum="2026-04-01"),
              b("B2", brutto="20.00", nummer="R-1002", datum="2026-04-02", aussteller="Muster Druck GmbH")]
    assert _sammel([t("T1", betrag=-5000, zweck="R-1001 R-1002")], belege) == []
    assert _sammel([t("T1", betrag=-5000, gegen="Beispiel Software und Muster Druck")], belege) == []


def test_140_ac4_beleg_ausserhalb_des_fensters():
    # GIVEN ein Beleg der Kombination liegt außerhalb des Fensters (8 Tage nach bzw. 61 Tage vor dem Zahltag)
    # WHEN ordne_sammel_zu läuft
    # THEN keine Zeile; an den Grenzen (7 bzw. 60 Tage) dagegen schon
    zahlung = t("T1", betrag=-5000, zweck="R-1001 R-1002")
    for datum in ("2026-04-18", "2026-02-08"):
        belege = [b("B1", brutto="30.00", nummer="R-1001", datum="2026-04-01"),
                  b("B2", brutto="20.00", nummer="R-1002", datum=datum)]
        assert _sammel([zahlung], belege) == []
    for datum in ("2026-04-17", "2026-02-09"):
        belege = [b("B1", brutto="30.00", nummer="R-1001", datum="2026-04-01"),
                  b("B2", brutto="20.00", nummer="R-1002", datum=datum)]
        assert len(_sammel([zahlung], belege)) == 2


def test_140_ac4_beleg_ist_eins_zu_eins_kandidat_einer_anderen_offenen_zahlung():
    # GIVEN R-1002 (20 €) ist nach _regel Kandidat einer anderen offenen Zahlung -20 €
    # WHEN ordne_sammel_zu läuft
    # THEN keine Zeile (der Fall gehört der 1:1-Regel)
    andere = t("T2", betrag=-2000, datum="2026-04-12T09:00:00+00:00")
    assert _sammel([t("T1", betrag=-5000, zweck="R-1001 R-1002"), andere], _zwei_rechnungen()) == []


def test_140_ac4_schon_vergebener_beleg_oder_zahlung():
    # GIVEN ein Beleg der Kombination (oder die Zahlung) ist schon vergeben
    # WHEN ordne_sammel_zu läuft
    # THEN keine Zeile
    zahlung = t("T1", betrag=-5000, zweck="R-1001 R-1002")
    assert _sammel([zahlung], _zwei_rechnungen(), {"B2"}) == []
    assert _sammel([zahlung], _zwei_rechnungen(), {"T1"}) == []


def test_140_ac4_voraussetzungen_wie_bei_der_eins_zu_eins_regel():
    zahlung = t("T1", betrag=-5000, zweck="R-1001 R-1002")
    for anders in (dict(art="gutschrift"), dict(waehrung="USD"), dict(datum=None), dict(aussteller="")):
        belege = [b("B1", brutto="30.00", nummer="R-1001", datum="2026-04-01"),
                  b("B2", **{"brutto": "20.00", "nummer": "R-1002", "datum": "2026-04-02", **anders})]
        assert _sammel([zahlung], belege) == [], anders
    assert _sammel([t("T1", betrag=-5000, zweck="R-1001 R-1002", status="ToPay")], _zwei_rechnungen()) == []
    assert _sammel([t("T1", betrag=-5000, zweck="R-1001 R-1002", waehrung="USD")], _zwei_rechnungen()) == []


def test_140_f001_aussteller_ohne_wortzeichen_ist_nicht_frei():
    # GIVEN R-1001 (30,00 €) von Aussteller „&&“ und R-1002 (20,00 €) von Aussteller „--“, beide normiert leer
    # WHEN ordne_sammel_zu läuft für eine Zahlung -50,00 €, die beide Nummern nennt
    # THEN keine Zeile (wie Belege ohne Aussteller)
    belege = [b("B1", brutto="30.00", nummer="R-1001", datum="2026-04-01", aussteller="&&"),
              b("B2", brutto="20.00", nummer="R-1002", datum="2026-04-02", aussteller="--")]
    assert _sammel([t("T1", betrag=-5000, gegen="Zahlungsdienst Nord", zweck="Rechnungen R-1001 und R-1002")], belege) == []


def test_140_ac5_gemeinsamer_beleg_zweier_zahlungen_beide_offen_reihenfolge_egal():
    # GIVEN T1 (-50 €) geht nur mit B1 + B2, T2 (-35 €) nur mit B2 + B3 auf; T3 (-21 €) hat eine eigene Lösung
    # WHEN ordne_sammel_zu läuft, auch mit umgedrehter Reihenfolge der Eingaben
    # THEN bleiben T1 und T2 offen, T3 wird zugeordnet, und das Ergebnis ist in beiden Reihenfolgen gleich
    zahlungen = [t("T1", betrag=-5000, zweck="Sammelüberweisung"),
                 t("T2", betrag=-3500, datum="2026-04-12T09:00:00+00:00", zweck="Sammelüberweisung"),
                 t("T3", betrag=-2100, gegen="Muster Druck GmbH", zweck="Sammelüberweisung")]
    belege = [b("B1", brutto="30.00", datum="2026-04-01"), b("B2", brutto="20.00", datum="2026-04-02"),
              b("B3", brutto="15.00", datum="2026-04-03"),
              b("B4", brutto="12.00", datum="2026-04-01", aussteller="Muster Druck GmbH"),
              b("B5", brutto="9.00", datum="2026-04-02", aussteller="Muster Druck GmbH")]
    vorwaerts = zuordnung.ordne_sammel_zu(zahlungen, belege, set())
    assert sorted(vorwaerts) == [("T3", "B4", 1200, "sammel-name"), ("T3", "B5", 900, "sammel-name")]
    assert zuordnung.ordne_sammel_zu(zahlungen[::-1], belege[::-1], set()) == vorwaerts
    assert _sammel(zahlungen[:2], belege[:3]) == [] and _sammel(zahlungen[1::-1], belege[2::-1]) == []


def _gruppe(anzahl: int):
    """Belege eines Ausstellers mit 1, 2, 4, … €: jede Summe hat genau eine Kombination."""
    return [b(f"B{i:02d}", brutto=f"{2 ** i}.00", datum="2026-04-01") for i in range(anzahl)]


def test_140_ac6_mehr_als_zwoelf_kandidaten_bleibt_offen_und_schnell():
    # GIVEN eine Gruppe mit 13 Kandidaten eines Ausstellers und eine Zahlung -3,00 € (eindeutig 1 € + 2 €)
    # WHEN ordne_sammel_zu läuft
    # THEN bleibt die Zahlung offen, und der Aufruf endet in unter 1 Sekunde; mit 12 Kandidaten wird zugeordnet
    import time

    zahlung = t("T1", betrag=-300, zweck="Sammelüberweisung")
    assert _sammel([zahlung], _gruppe(12)) == [("T1", "B00", 100, "sammel-name"), ("T1", "B01", 200, "sammel-name")]
    start = time.perf_counter()
    ergebnis = zuordnung.ordne_sammel_zu([zahlung], _gruppe(13), set())
    dauer = time.perf_counter() - start
    assert ergebnis == []
    assert dauer < 1.0


def test_140_ac6_hoechstens_sechs_belege_je_sammelzahlung():
    zahlung6 = t("T1", betrag=-(2 ** 6 - 1) * 100, zweck="Sammelüberweisung")  # 1 + 2 + … + 32: sechs Belege
    assert len(_sammel([zahlung6], _gruppe(8))) == 6
    zahlung7 = t("T1", betrag=-(2 ** 7 - 1) * 100, zweck="Sammelüberweisung")  # sieben Belege: zu viele
    assert _sammel([zahlung7], _gruppe(8)) == []


def test_140_ac7_zwei_raten_auf_eine_rechnung():
    # GIVEN R-1001 (30,00 €) und zwei Zahlungen -10,00 € und -20,00 € mit „R-1001“ im Zweck
    # WHEN ordne_teil_zu läuft
    # THEN beide mit Regel teil und Beträgen 1000 und 2000
    zahlungen = [t("T1", betrag=-1000, zweck="Rate 1 R-1001"),
                 t("T2", betrag=-2000, datum="2026-04-20T09:00:00+00:00", zweck="Rate 2 R-1001")]
    belege = [b("B1", brutto="30.00", nummer="R-1001")]
    assert _teil(zahlungen, belege) == [("T1", "B1", 1000, "teil"), ("T2", "B1", 2000, "teil")]


def test_140_ac7_teilbetraege_und_spaeterer_lauf_ueber_den_speicher(tmp_path):
    # GIVEN die beiden Raten sind gespeichert (Teile schon 3000)
    # WHEN ein späterer Lauf eine Zahlung -5,00 € auf R-1001 sieht
    # THEN wird sie nicht zugeordnet; teilbetraege zählt nur Belege, deren Zeilen alle Regel teil tragen
    s = zuordnung.Speicher(tmp_path / "bewegungen.sqlite")
    belege = [b("B1", brutto="30.00", nummer="R-1001")]
    raten = [t("T1", betrag=-1000, zweck="Rate 1 R-1001"),
             t("T2", betrag=-2000, datum="2026-04-20T09:00:00+00:00", zweck="Rate 2 R-1001")]
    s.speichere({}, zuordnung.ordne_teil_zu(raten, belege, set(), s.teilbetraege()), "2026-04-21T05:17:00+00:00")
    s.speichere({}, [("T7", "B7", 500, "teil"), ("T8", "B7", 700, "name"), ("T9", "B9", 4200, "sammel-name")],
                "2026-04-21T05:17:00+00:00")
    assert s.teilbetraege() == {"B1": 3000}
    _, paare, _ = s.lese()
    vergeben = {x for p in paare for x in p}
    weitere = t("T3", betrag=-500, datum="2026-04-25T09:00:00+00:00", zweck="Rate 3 R-1001")
    assert zuordnung.ordne_teil_zu(raten + [weitere], belege, vergeben, s.teilbetraege()) == []


def test_140_ac7_teilbetraege_leer_ohne_zeilen(tmp_path):
    assert zuordnung.Speicher(tmp_path / "bewegungen.sqlite").teilbetraege() == {}


def test_140_ac8_spaetere_rate_bis_zum_brutto():
    # GIVEN R-1001 (30,00 €) mit gespeicherter Teilzahlung 1000
    # WHEN ein späterer Lauf eine Zahlung -20,00 € mit „R-1001“ sieht
    # THEN wird sie zugeordnet; bei -25,00 € (Summe über Brutto) nicht
    belege = [b("B1", brutto="30.00", nummer="R-1001")]
    vorher = {"T1", "B1"}
    zwanzig = t("T2", betrag=-2000, datum="2026-04-20T09:00:00+00:00", zweck="Rest R-1001")
    assert _teil([zwanzig], belege, vorher, {"B1": 1000}) == [("T2", "B1", 2000, "teil")]
    fuenfundzwanzig = t("T2", betrag=-2500, datum="2026-04-20T09:00:00+00:00", zweck="Rest R-1001")
    assert _teil([fuenfundzwanzig], belege, vorher, {"B1": 1000}) == []


def test_140_ac8_neue_raten_zusammen_ueber_brutto_keine():
    belege = [b("B1", brutto="30.00", nummer="R-1001")]
    zahlungen = [t("T2", betrag=-1500, datum="2026-04-20T09:00:00+00:00", zweck="Rate R-1001"),
                 t("T3", betrag=-1000, datum="2026-04-21T09:00:00+00:00", zweck="Rate R-1001")]
    assert _teil(zahlungen, belege, {"T1", "B1"}, {"B1": 1000}) == []  # 1000 + 1500 + 1000 > 3000
    assert _teil(zahlungen, belege, {"T1", "B1"}, {"B1": 500}) == [("T2", "B1", 1500, "teil"),
                                                                    ("T3", "B1", 1000, "teil")]  # genau 3000


def test_140_ac9_keine_teilzahlung_ohne_eindeutige_nummer_oder_bei_zu_hohem_betrag():
    # GIVEN ein Zweck mit zwei Belegnummern oder keiner, eine Nummer eines 1:1 oder per Sammelzahlung vergebenen
    #       Belegs, oder ein Betrag gleich oder größer als das Brutto
    # WHEN ordne_teil_zu läuft
    # THEN keine Zeile
    belege = [b("B1", brutto="30.00", nummer="R-1001"), b("B2", brutto="50.00", nummer="R-1002")]
    assert _teil([t("T1", betrag=-1000, zweck="R-1001 R-1002")], belege) == []
    assert _teil([t("T1", betrag=-1000, zweck="Rate April")], belege) == []
    assert _teil([t("T1", betrag=-1000, zweck="Rate R-1001")], belege, {"B1"}) == []  # 1:1 vergeben
    assert _teil([t("T1", betrag=-1000, zweck="Rate R-1001")], belege, {"B1", "B2"}, {"B2": 1000}) == []  # Sammel
    assert _teil([t("T1", betrag=-3000, zweck="Rate R-1001")], belege) == []
    assert _teil([t("T1", betrag=-3500, zweck="Rate R-1001")], belege) == []
    assert _teil([t("T1", betrag=-1000, zweck="Rate R-1001")], belege) == [("T1", "B1", 1000, "teil")]  # Gegenprobe


def test_140_ac9_vergebene_zahlung_und_nummer_ausserhalb_des_fensters():
    belege = [b("B1", brutto="30.00", nummer="R-1001")]
    assert _teil([t("T1", betrag=-1000, zweck="Rate R-1001")], belege, {"T1"}) == []
    spaet = t("T1", betrag=-1000, datum="2026-06-03T09:00:00+00:00", zweck="Rate R-1001")  # 61 Tage danach
    assert _teil([spaet], belege) == []


# ==== #5: teilweise bezahlt mit Restbetrag ========================================================================

def _teil_db(tmp_path, belege, paare, zahlungen):
    from conftest import zahlungen_anlegen

    pfad = tmp_path / "daten" / "bewegungen.sqlite"
    zahlungen_anlegen(pfad, zahlungen)
    zuordnung.Speicher(pfad).speichere(dict(belege), paare, "2026-12-04T05:17:00+00:00")
    return pfad


def _r1001(sha="R1", brutto="480.00"):
    return b(sha, brutto=brutto, nummer="R-1001", datum="2026-11-10", aussteller="Muster Büroservice GmbH")


def test_5_ac1_rechnungsbetrag_und_zahlungen_nach_datum(tmp_path):
    # GIVEN R-1001 (480,00 €) und zwei Zahlungen vom 12.11. (200,00 €) und 03.12.2026 (100,00 €) mit Regel teil
    # WHEN lies_teilzahlungen läuft
    # THEN Rechnungsbetrag 48000, die beiden Zahlungen nach Datum, Summe 30000
    from conftest import zahlung

    pfad = _teil_db(tmp_path, [_r1001()], [("T2", "R1", 10000, "teil"), ("T1", "R1", 20000, "teil")],
                    [zahlung("T1", "2026-11-12", -20000, zweck="Rate 1 R-1001"),
                     zahlung("T2", "2026-12-03", -10000, zweck="Rate 2 R-1001")])
    ergebnis = zuordnung.lies_teilzahlungen(pfad)
    assert ergebnis == {"R1": {"rechnungsbetrag": 48000, "zahlungen": [{"datum": "2026-11-12", "betrag": 20000},
                                                                        {"datum": "2026-12-03", "betrag": 10000}]}}
    assert sum(z["betrag"] for z in ergebnis["R1"]["zahlungen"]) == 30000


def test_5_ac1_gleicher_tag_nach_finom_id(tmp_path):
    from conftest import zahlung

    pfad = _teil_db(tmp_path, [_r1001()], [("T9", "R1", 1000, "teil"), ("T3", "R1", 2000, "teil")],
                    [zahlung("T9", "2026-11-12", -1000), zahlung("T3", "2026-11-12", -2000)])
    assert zuordnung.lies_teilzahlungen(pfad)["R1"]["zahlungen"] == [{"datum": "2026-11-12", "betrag": 2000},
                                                                      {"datum": "2026-11-12", "betrag": 1000}]


def test_5_ac2_bezahlt_eins_zu_eins_ohne_zuordnung_und_gemischt_fehlen(tmp_path):
    # GIVEN ein voll bezahlter (Summe = Betrag), ein überzahlter, ein 1:1 zugeordneter (Regel nummer), einer ohne
    #       Zuordnung und einer mit gemischten Regeln; dazu R-1001, teilweise bezahlt
    # WHEN lies_teilzahlungen läuft
    # THEN steht nur R-1001 im Ergebnis
    from conftest import zahlung

    belege = [_r1001(), _r1001("VOLL", "300.00"), _r1001("MEHR", "300.00"), _r1001("EINS", "119.00"),
              _r1001("OHNE", "50.00"), _r1001("MIX", "500.00")]
    paare = [("T1", "R1", 20000, "teil"), ("V1", "VOLL", 10000, "teil"), ("V2", "VOLL", 20000, "teil"),
             ("U1", "MEHR", 20000, "teil"), ("U2", "MEHR", 20000, "teil"), ("E1", "EINS", 11900, "nummer"),
             ("M1", "MIX", 10000, "teil"), ("M2", "MIX", 5000, "name")]
    pfad = _teil_db(tmp_path, belege, paare, [zahlung(p[0], "2026-11-20", -p[2]) for p in paare])
    assert set(zuordnung.lies_teilzahlungen(pfad)) == {"R1"}


def test_5_ac2_ohne_bekanntes_positives_brutto_kein_eintrag(tmp_path):
    from conftest import zahlung

    belege = [_r1001("LEER", None), _r1001("NULL", "0.00")]
    paare = [("T1", "LEER", 1000, "teil"), ("T2", "NULL", 1000, "teil"), ("T3", "FEHLT", 1000, "teil")]
    pfad = _teil_db(tmp_path, belege, paare, [zahlung(p[0], "2026-11-20", -p[2]) for p in paare])
    assert zuordnung.lies_teilzahlungen(pfad) == {}


def test_5_ac2_ohne_datei_oder_tabelle_leer_und_legt_nichts_an(tmp_path):
    from conftest import zahlung, zahlungen_anlegen

    pfad = tmp_path / "bewegungen.sqlite"
    assert zuordnung.lies_teilzahlungen(pfad) == {} and not pfad.exists()
    sqlite3.connect(pfad).close()
    assert zuordnung.lies_teilzahlungen(pfad) == {}
    db = sqlite3.connect(pfad)
    assert db.execute("SELECT count(*) FROM sqlite_master").fetchone() == (0,)
    db.close()
    # zuordnung und beleg_angaben, aber keine transaktion
    zuordnung.Speicher(pfad).speichere(dict([_r1001()]), [("T1", "R1", 20000, "teil")], "2026-12-04T05:17:00+00:00")
    assert zuordnung.lies_teilzahlungen(pfad) == {}
    # transaktion und zuordnung, aber kein beleg_angaben
    pfad2 = tmp_path / "zwei" / "bewegungen.sqlite"
    zahlungen_anlegen(pfad2, [zahlung("T1", "2026-11-12", -20000)])
    db = sqlite3.connect(pfad2)
    db.execute(zuordnung.TABELLEN[0])
    db.execute("INSERT INTO zuordnung VALUES ('T1', 'R1', 20000, 'teil', 'x', 'x')")
    db.commit()
    db.close()
    assert zuordnung.lies_teilzahlungen(pfad2) == {}
    db = sqlite3.connect(pfad2)
    assert {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")} == {"transaktion", "zuordnung"}
    db.close()


def test_69_monatsfolge_gleicher_betrag_wird_monatsweise_zugeordnet():
    """Erfundene Folge: jeden 3. 9,90 € an Beispiel Hosting GmbH, Rechnung jeweils am 1."""
    zahlungen = [t(f"M{m}", betrag=-990, datum=f"2026-0{m}-03T09:00:00+00:00", gegen="Beispiel Hosting GmbH") for m in (3, 4, 5)]
    belege = [b(f"R{m}", brutto="9.90", datum=f"2026-0{m}-01", aussteller="Beispiel Hosting GmbH") for m in (3, 4, 5)]
    assert ordne_zu(zahlungen, belege, set()) == [("M3", "R3", 990, "name"), ("M4", "R4", 990, "name"), ("M5", "R5", 990, "name")]


def test_69_fehlende_rechnung_verschiebt_nichts_um_einen_monat():
    zahlungen = [t(f"M{m}", betrag=-990, datum=f"2026-0{m}-03T09:00:00+00:00", gegen="Beispiel Hosting GmbH") for m in (3, 4, 5)]
    belege = [b(f"R{m}", brutto="9.90", datum=f"2026-0{m}-01", aussteller="Beispiel Hosting GmbH") for m in (3, 5)]
    assert ordne_zu(zahlungen, belege, set()) == [("M3", "R3", 990, "name"), ("M5", "R5", 990, "name")]


def test_70_nummerntreffer_mit_gleichem_betrag_hat_vorrang():
    belege = [b("B1", nummer="20417"), b("B2", nummer="20418", datum="2026-04-05")]
    assert ordne_zu([t("T1", zweck="Rechnung 20417")], belege, set()) == [("T1", "B1", 11900, "nummer")]


def test_70_nummerntreffer_gilt_ueber_das_zeitfenster_hinaus():
    zahlung = t("T1", datum="2026-06-12T09:00:00+00:00", zweck="Rechnung 20417")  # 70 Tage nach dem Beleg
    assert ordne_zu([zahlung], [b("B1", nummer="20417")], set()) == [("T1", "B1", 11900, "nummer")]
    assert ordne_zu([t("T1", datum="2026-06-12T09:00:00+00:00")], [b("B1")], set()) == []


def test_70_zwei_nummerntreffer_bleiben_mehrdeutig():
    belege = [b("B1", nummer="20417"), b("B2", nummer="20417", datum="2026-04-05")]
    assert ordne_zu([t("T1", zweck="Rechnung 20417")], belege, set()) == []


def test_71_nummer_im_feld_der_gegenpartei_zaehlt_wie_im_zweck():
    """#71 (erfunden): Rechnungsnummer steht bei der Gegenpartei, der Zweck ist leer."""
    z = t("T1", gegen="INV-1001-A", zweck="")
    assert ordne_zu([z], [b("B1", aussteller="Andere Firma AG", nummer="INV-1001-A")], set()) == [("T1", "B1", 11900, "nummer")]
    assert ordne_zu([z], [b("B1", aussteller="Andere Firma AG", nummer="INV-2002-B")], set()) == []


def test_72_bankname_aus_bestaetigtem_paar_gelernt():
    """Bank nennt „BSP Handel GmbH“, der Beleg stammt von „BSP Logistik AG“: erst die Rechnungsnummer im Zweck bestätigt
    das Paar, danach trifft derselbe Bankname den Aussteller auch ohne Nummer."""
    gegen = "BSP Handel GmbH"
    marz = t("T1", gegen=gegen, zweck="Rechnung ERF20260101", datum="2026-03-10T09:00:00+00:00")
    apr = t("T2", betrag=-5000, gegen=gegen, datum="2026-04-10T09:00:00+00:00")
    belege = [b("B1", datum="2026-03-03", aussteller="BSP Logistik AG", nummer="ERF-2026-0101"),
              b("B2", brutto="50.00", aussteller="BSP Logistik AG")]
    assert ordne_zu([apr], belege, set()) == []  # ohne bestätigtes Paar bleibt es offen
    assert ordne_zu([marz, apr], belege, set()) == [("T1", "B1", 11900, "nummer"), ("T2", "B2", 5000, "name")]
    # gelernt aus einem früheren Lauf (Paar schon vergeben): der Bankname gilt weiter
    assert ordne_zu([marz, apr], belege, {"T1", "B1"}, bestaetigt=[("T1", "B1")]) == [("T2", "B2", 5000, "name")]


def test_72_gelernter_name_gilt_nur_fuer_denselben_bankname():
    marz = t("T1", gegen="BSP Handel GmbH", zweck="ERF20260101", datum="2026-03-10T09:00:00+00:00")
    andere = t("T2", betrag=-5000, gegen="Anderer Name", datum="2026-04-10T09:00:00+00:00")
    belege = [b("B1", datum="2026-03-03", aussteller="BSP Logistik AG", nummer="ERF-2026-0101"),
              b("B2", brutto="50.00", aussteller="BSP Logistik AG")]
    assert ordne_zu([marz, andere], belege, set()) == [("T1", "B1", 11900, "nummer")]


def test_72_speicher_liefert_nur_nummer_und_nachgereicht(tmp_path):
    sp = zuordnung.Speicher(tmp_path / "z.sqlite")
    sp.speichere({}, [("T1", "B1", 100, "nummer"), ("T2", "B2", 100, "name"), ("T3", "B3", 100, "nachgereicht")], "2026-04-01")
    assert sorted(sp.bestaetigte()) == [("T1", "B1"), ("T3", "B3")]


def test_73_zahlungsdienst_genuegt_betrag_und_zeit_bei_einem_kandidaten():
    """Bank nennt nur den Zahlungsdienst, der Beleg stammt vom Händler: Betrag und Zeitnähe genügen bei genau einem Kandidaten."""
    z = t("T1", gegen="PayPal *BEISPIELOPTIK", zweck="Kauf")
    assert ordne_zu([z], [b("B1", aussteller="Optik Beispiel GmbH")], set()) == [("T1", "B1", 11900, "zahlungsdienst")]


def test_73_zahlungsdienst_mehrdeutig_bleibt_offen():
    z = t("T1", gegen="Klarna Bank", zweck="")
    zwei_belege = [b("B1", aussteller="Optik A GmbH"), b("B2", aussteller="Optik B GmbH", datum="2026-04-05")]
    assert ordne_zu([z], zwei_belege, set()) == []
    zwei_zahlungen = [z, t("T2", gegen="PayPal *X", datum="2026-04-11T09:00:00+00:00")]
    assert ordne_zu(zwei_zahlungen, [b("B1", aussteller="Optik A GmbH")], set()) == []


def test_73_zahlungsdienst_nur_im_zeitfenster_und_nur_fuer_zahlungsdienste():
    assert ordne_zu([t("T1", gegen="PayPal *X")], [b("B1", aussteller="Optik A GmbH", datum="2026-01-01")], set()) == []
    assert ordne_zu([t("T1", gegen="Beispiel Bank Nord")], [b("B1", aussteller="Optik A GmbH")], set()) == []


def test_75_spaet_ausgestellte_rechnung_findet_fruehere_zahlung_bei_einem_kandidaten():
    """Kartenzahlung am 02.05., Rechnung vom 10.06. (39 Tage später), gleicher Name und Betrag: genau ein Kandidat genügt."""
    z = t("T1", datum="2026-05-02T09:00:00+00:00")
    assert ordne_zu([z], [b("B1", datum="2026-06-10")], set()) == [("T1", "B1", 11900, "frueh")]


def test_75_fruehe_zahlung_mehrdeutig_oder_ausserhalb_bleibt_offen():
    z = t("T1", datum="2026-05-02T09:00:00+00:00")
    zwei_belege = [b("B1", datum="2026-06-10"), b("B2", datum="2026-06-20")]
    assert ordne_zu([z], zwei_belege, set()) == []
    zwei_zahlungen = [z, t("T2", datum="2026-05-05T09:00:00+00:00")]
    assert ordne_zu(zwei_zahlungen, [b("B1", datum="2026-06-10")], set()) == []
    assert ordne_zu([z], [b("B1", datum="2026-08-10")], set()) == []  # über 60 Tage
    assert ordne_zu([t("T1", datum="2026-05-02T09:00:00+00:00", gegen="Anderer Name")], [b("B1", datum="2026-06-10")], set()) == []


def test_75_fruehes_fenster_stoert_gewohnte_zuordnung_nicht():
    """Ein Beleg im gewohnten Fenster behält seine Zahlung, der späte Kandidat macht sie nicht mehrdeutig."""
    z = t("T1", datum="2026-05-02T09:00:00+00:00")
    belege = [b("B1", datum="2026-04-30"), b("B2", datum="2026-06-10")]
    assert ordne_zu([z], belege, set()) == [("T1", "B1", 11900, "name")]


# ==== #75 (wieder geöffnet): gleichwertige späte Rechnungen paarweise (Spec docs/specs/fast/zuordnen-gleichwertig.md) ====
# Alle Daten erfunden: zwei Kartenzahlungen an „EXAMPLE CLOUD“, die USD-Rechnungen erst rund 30 Tage später ausgestellt.

def test_75_gleichwertig_ac1_zwei_usd_rechnungen_paarweise_frueh():
    """AC-1: zwei USD-Rechnungen (20.00, gleiches Datum 10.05.), 30 und 32 Tage nach zwei Kartenzahlungen: paarweise,
    Zahltag aufsteigend zu Beleg-Kennung aufsteigend (gleiches Belegdatum), Regel „frueh“."""
    zahlungen = [_karte("K1", betrag=-1855, tag="2026-04-08"), _karte("K2", betrag=-1870, tag="2026-04-10")]
    rechnungen = [_usd("U1", datum="2026-05-10"), _usd("U2", datum="2026-05-10")]
    erwartet = [("K1", "U1", 1855, "frueh"), ("K2", "U2", 1870, "frueh")]
    assert ordne_zu(zahlungen, rechnungen, set()) == erwartet
    assert ordne_zu(zahlungen[::-1], rechnungen[::-1], set()) == erwartet  # Eingabereihenfolge egal


def test_75_gleichwertig_ac1_reihenfolge_nach_zahltag_nicht_nach_zahlungskennung():
    """AC-1: die frühere Zahlung (Kennung K2) bekommt die Rechnung mit der kleineren Kennung."""
    zahlungen = [_karte("K1", betrag=-1855, tag="2026-04-10"), _karte("K2", betrag=-1870, tag="2026-04-08")]
    rechnungen = [_usd("U2", datum="2026-05-10"), _usd("U1", datum="2026-05-10")]
    assert ordne_zu(zahlungen, rechnungen, set()) == [("K1", "U2", 1855, "frueh"), ("K2", "U1", 1870, "frueh")]


def test_75_gleichwertig_ac2_ungleiche_anzahl_bleibt_offen():
    """AC-2: 2 Zahlungen und 1 Rechnung, oder 1 Zahlung und 2 Rechnungen: nichts wird zugeordnet."""
    k1, k2 = _karte("K1", betrag=-1855, tag="2026-04-08"), _karte("K2", betrag=-1870, tag="2026-04-10")
    u1, u2 = _usd("U1", datum="2026-05-10"), _usd("U2", datum="2026-05-10")
    assert ordne_zu([k1, k2], [u1], set()) == []
    assert ordne_zu([k1], [u1, u2], set()) == []


def test_75_gleichwertig_ac2_dritter_kandidat_bleibt_offen():
    """AC-2: eine dritte Rechnung (21.00), die nur zu K1 passt (Kursband 16,80–22,05 €), macht die Gruppe ungültig;
    ebenso eine dritte passende Zahlung."""
    zahlungen = [_karte("K1", betrag=-1700, tag="2026-04-08"), _karte("K2", betrag=-1650, tag="2026-04-10")]
    rechnungen = [_usd("U1", datum="2026-05-10"), _usd("U2", datum="2026-05-10"), _usd("U3", brutto="21.00", datum="2026-05-12")]
    assert ordne_zu(zahlungen, rechnungen, set()) == []
    dritte_zahlung = _karte("K3", betrag=-1880, tag="2026-04-12")
    assert ordne_zu([*zahlungen, dritte_zahlung], rechnungen[:2], set()) == []


def test_75_gleichwertig_ac3_verschiedene_betraege_keine_gruppe():
    """AC-3: Rechnungen über 20.00 und 25.00 USD; beide Zahlungen liegen in beiden Kursbändern: nichts wird zugeordnet."""
    zahlungen = [_karte("K1", betrag=-2050, tag="2026-04-08"), _karte("K2", betrag=-2080, tag="2026-04-10")]
    rechnungen = [_usd("U1", datum="2026-05-10"), _usd("U2", brutto="25.00", datum="2026-05-10")]
    assert ordne_zu(zahlungen, rechnungen, set()) == []


def test_75_gleichwertig_ac3_verschiedene_aussteller_keine_gruppe():
    """AC-3: gleicher Betrag, aber zwei Aussteller, die beide den Banknamen treffen: nichts wird zugeordnet."""
    zahlungen = [_karte("K1", betrag=-1855, tag="2026-04-08"), _karte("K2", betrag=-1870, tag="2026-04-10")]
    rechnungen = [b("U1", brutto="20.00", datum="2026-05-10", aussteller="Example Cloud Inc.", waehrung="USD"),
                  b("U2", brutto="20.00", datum="2026-05-10", aussteller="Example Cloud Ltd.", waehrung="USD")]
    assert ordne_zu(zahlungen, rechnungen, set()) == []


def test_75_gleichwertig_ac4_einzelpaar_eur_wie_bisher():
    """AC-4: ein EUR-Einzelpaar verhält sich wie bisher: früh mit genau einem Kandidaten, gewohnt im üblichen Fenster."""
    assert ordne_zu([t("T1", datum="2026-05-02T09:00:00+00:00")], [b("B1", datum="2026-06-10")], set()) == [
        ("T1", "B1", 11900, "frueh")]
    assert ordne_zu([t("T1")], [b("B1")], set()) == [("T1", "B1", 11900, "name")]
    assert ordne_zu([t("T1", betrag=-11800, datum="2026-05-02T09:00:00+00:00")], [b("B1", datum="2026-06-10")], set()) == []


# ==== #116: Bankname ohne Leerzeichen trifft Aussteller mit Leerzeichen (alle Daten erfunden) ====

def test_116_bankname_zusammengeschrieben_trifft_aussteller_mit_leerzeichen():
    """Bank „EXAMPLEPAY.COM“, Aussteller „Example Pay Pte. Ltd.“: Namenstreffer, auch im frühen Fenster."""
    z = t("T1", gegen="EXAMPLEPAY.COM")
    assert ordne_zu([z], [b("B1", aussteller="Example Pay Pte. Ltd.")], set()) == [("T1", "B1", 11900, "name")]
    z = t("T1", gegen="EXAMPLEPAY.COM", datum="2026-05-02T09:00:00+00:00")
    assert ordne_zu([z], [b("B1", datum="2026-06-10", aussteller="Example Pay Pte. Ltd.")], set()) == [("T1", "B1", 11900, "frueh")]


def test_116_anderer_name_bleibt_ohne_treffer():
    z = t("T1", gegen="EXAMPLEPAY.COM")
    assert ordne_zu([z], [b("B1", aussteller="Beispiel Handel GmbH")], set()) == []


# ---- #156: Zahlungen mit Beleg im DATEV-Bestand (Spec docs/specs/fast/datev-deckung.md) ----------------------------


def test_156_ac1_bestandsdatei_deckt_offene_zahlung():
    assert zuordnung.ordne_datev_zu([t("Z1")], [], [b("D1")], set()) == [("Z1", "D1", 11900, "name")]


def test_156_ac2_archiv_hat_vorrang_und_mehrdeutig_bleibt_offen():
    # Zahlung mit Archiv-Beleg (vergeben) bekommt keine Deckung
    assert zuordnung.ordne_datev_zu([t("Z1")], [b("A1")], [b("D1")], {"Z1", "A1"}) == []
    # eine Bestandsdatei, zwei gleich passende Zahlungen: keine Mehrfachzuordnung, beide offen
    assert zuordnung.ordne_datev_zu([t("Z1"), t("Z2")], [], [b("D1")], set()) == []
    # freier Archiv-Beleg passt genauso: nicht eindeutig, nie ein Paar mit dem Archiv-Beleg
    assert zuordnung.ordne_datev_zu([t("Z1")], [b("A1")], [b("D1")], set()) == []
    # schon vergebene Bestandsdatei zählt nicht
    assert zuordnung.ordne_datev_zu([t("Z1")], [], [b("D1")], {"D1"}) == []


def test_156_ac1_ac4_deckung_verbirgt_die_zahlung_und_zaehlt(tmp_path):
    pfad = _zahlungen_db(tmp_path)
    s = zuordnung.Speicher(pfad)
    assert zuordnung.zaehle_datev(pfad, "2026-10-01", "2026-12-31") == 0
    s.decke([("Z-NEU", "D-NEU", 490, "name")], "2026-12-01T05:17:00+00:00")
    offen = [z["finom_id"] for z in zuordnung.lies_offene_zahlungen(pfad, "2026-10-01", "2026-12-31")]
    assert "Z-NEU" not in offen and "Z-ALT" in offen
    assert zuordnung.zaehle_datev(pfad, "2026-10-01", "2026-12-31") == 1
    assert zuordnung.zaehle_datev(pfad, "2026-12-01", "2026-12-31") == 0  # nur im Zeitraum


def test_156_ac6_zweites_decken_ohne_doppelte_eintraege_und_vergeben(tmp_path):
    pfad = _zahlungen_db(tmp_path)
    s = zuordnung.Speicher(pfad)
    assert s.datev_vergeben() == set()
    s.decke([("Z-NEU", "D-NEU", 490, "name")], "2026-12-01T05:17:00+00:00")
    s.decke([("Z-NEU", "D-NEU", 490, "name"), ("Z-ALT", "D-NEU", 250000, "name")], "2026-12-02T05:17:00+00:00")
    db = sqlite3.connect(pfad)
    try:
        assert db.execute("SELECT finom_id, sha256 FROM datev_deckung").fetchall() == [("Z-NEU", "D-NEU")]
    finally:
        db.close()
    s.kein_beleg("Z-ALT", "Bankgebühr", "2026-12-02T05:17:00+00:00")
    assert s.datev_vergeben() == {"Z-NEU", "D-NEU", "Z-ALT"}


def test_156_ac2_gedeckte_zahlung_mit_spaeterem_archiv_beleg_zaehlt_nicht_doppelt(tmp_path):
    pfad = _zahlungen_db(tmp_path)
    s = zuordnung.Speicher(pfad)
    s.decke([("Z-ZUGEORDNET", "D-X", 11900, "name")], "2026-12-01T05:17:00+00:00")
    assert zuordnung.zaehle_datev(pfad, "2026-10-01", "2026-12-31") == 0


def test_156_ac5_ohne_tabelle_zaehlt_null_und_legt_nichts_an(tmp_path):
    pfad = _zahlungen_db(tmp_path)
    assert zuordnung.zaehle_datev(pfad, "2026-01-01", "2026-12-31") == 0
    assert zuordnung.zaehle_datev(tmp_path / "fehlt.sqlite", "2026-01-01", "2026-12-31") == 0
    assert not (tmp_path / "fehlt.sqlite").exists()
    db = sqlite3.connect(pfad)
    try:
        assert "datev_deckung" not in {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    finally:
        db.close()


# ---- #168: Regel „eindeutig“ bei abweichendem Namen (Spec docs/specs/fast/zuordnung-namensbruecke.md) ----------------
# Erfunden: Konto „Bahn Vertrieb GmbH“, Rechnung „Ostwind Fernverkehr AG“ (kein gemeinsames Namenswort, kein Zahlungsdienst).
# Zahltag 10.04.2026; das Belegdatum liegt 0 bis 3 Tage davor.

def _z168(fid="T1", zweck="Lastschrift", **k):
    return t(fid, gegen="Bahn Vertrieb GmbH", zweck=zweck, **k)


def _b168(sha="B1", datum="2026-04-09", **k):
    return b(sha, datum=datum, aussteller="Ostwind Fernverkehr AG", **k)


def test_168_ac1_einziger_beleg_gleichen_betrags_wird_eindeutig_zugeordnet():
    assert ordne_zu([_z168()], [_b168()], set()) == [("T1", "B1", 11900, "eindeutig")]
    assert ordne_zu([_z168()], [_b168(datum="2026-04-10")], set()) == [("T1", "B1", 11900, "eindeutig")]  # am Zahltag
    assert ordne_zu([_z168()], [_b168(datum="2026-04-07")], set()) == [("T1", "B1", 11900, "eindeutig")]  # 3 Tage davor


def test_168_ac2_zweiter_beleg_gleichen_betrags_im_weiten_fenster_bleibt_offen():
    for datum in ("2025-06-14", "2026-05-10", "2025-04-10", "2026-06-09"):  # 300 davor, 30 danach, Grenzen 365 und 60
        zweiter = b("B2", datum=datum, aussteller="Andere Firma AG")
        assert ordne_zu([_z168()], [_b168(), zweiter], set()) == [], datum


def test_168_ac2_beleg_ausserhalb_des_weiten_fensters_stoert_nicht():
    for datum in ("2025-04-09", "2026-06-10"):  # 366 Tage davor, 61 Tage danach
        zweiter = b("B2", datum=datum, aussteller="Andere Firma AG")
        assert ordne_zu([_z168()], [_b168(), zweiter], set()) == [("T1", "B1", 11900, "eindeutig")], datum


def test_168_ac3_zweite_offene_zahlung_gleichen_betrags_im_weiten_fenster_beide_offen():
    for datum in ("2026-08-10T09:00:00+00:00", "2026-03-01T09:00:00+00:00"):  # 123 Tage nach, 39 Tage vor dem Beleg
        zweite = t("T2", datum=datum, gegen="Anderes Konto Nord", zweck="Lastschrift")
        assert ordne_zu([_z168(), zweite], [_b168()], set()) == [], datum


def test_168_ac4_fenster_waehrung_und_art_ohne_paar():
    assert ordne_zu([_z168()], [_b168(datum="2026-04-05")], set()) == []  # 5 Tage davor
    assert ordne_zu([_z168()], [_b168(datum="2026-04-11")], set()) == []  # 1 Tag danach
    assert ordne_zu([_z168()], [_b168(waehrung="USD")], set()) == []  # Beleg in USD (im Kursband)
    assert ordne_zu([_z168()], [_b168(waehrung="GBP")], set()) == []
    assert ordne_zu([_z168(waehrung="USD")], [_b168()], set()) == []  # Zahlung nicht in EUR
    assert ordne_zu([_z168()], [_b168(art="gutschrift")], set()) == []  # Gutschrift zu einer Ausgabe
    assert ordne_zu([_z168()], [_b168(brutto="119.01")], set()) == []  # Betrag nicht exakt


def test_168_ac4_eingang_mit_gutschrift_ist_erlaubt():
    """Gegenprobe zur Art: ein Eingang passt wie in `_regel` auch zu einer Gutschrift."""
    assert ordne_zu([_z168(betrag=11900)], [_b168(art="gutschrift")], set()) == [("T1", "B1", 11900, "eindeutig")]


def test_168_ac5_zwei_dateien_derselben_rechnung_ein_paar_mit_kleinster_kennung():
    zwei = [_b168(s, nummer="FV-2026-0042") for s in ("B1b", "B1a")]
    assert ordne_zu([_z168()], zwei, set()) == [("T1", "B1a", 11900, "eindeutig")]
    ohne = [_b168(s) for s in ("X1", "X2")]  # ohne Nummer zwei Belege: mehrdeutig
    assert ordne_zu([_z168()], ohne, set()) == []


def test_168_ac6_bisherige_regeln_bleiben_unveraendert():
    assert ordne_zu([t("T1")], [b("B1", datum="2026-04-09")], set()) == [("T1", "B1", 11900, "name")]
    mit_nummer = _z168(zweck="Rechnung FV20260042")
    assert ordne_zu([mit_nummer], [_b168(nummer="FV-2026-0042")], set()) == [("T1", "B1", 11900, "nummer")]
    dienst = t("T1", gegen="PayPal *FAHRKARTE", zweck="Kauf")
    assert ordne_zu([dienst], [_b168()], set()) == [("T1", "B1", 11900, "zahlungsdienst")]
    spaet = t("T1", datum="2026-05-02T09:00:00+00:00")
    assert ordne_zu([spaet], [b("B1", datum="2026-06-10")], set()) == [("T1", "B1", 11900, "frueh")]
    # Zahlung mit Namenstreffer (5 Tage) behält ihren Beleg; ein fremder Beleg gleichen Betrags am Vortag bleibt frei
    belege = [b("B1", datum="2026-04-05"), _b168("B2")]
    assert ordne_zu([t("T1")], belege, set()) == [("T1", "B1", 11900, "name")]
    assert ordne_zu([t("T1")], belege[::-1], set()) == [("T1", "B1", 11900, "name")]


def test_168_ac7_bruecke_lernt_aus_eindeutig(tmp_path):
    """Früher „eindeutig“ gepaart: „Abo App“ ↔ „Beispiel Software GmbH“; im April trägt die Brücke den Namen, obwohl ein
    zweiter Beleg gleichen Betrags eines anderen Ausstellers im weiten Fenster liegt."""
    sp = zuordnung.Speicher(tmp_path / "z.sqlite")
    sp.speichere({}, [("T0", "B0", 11900, "eindeutig"), ("T9", "B9", 100, "name")], "2026-03-12T05:17:00+00:00")
    assert sorted(sp.bestaetigte()) == [("T0", "B0")]
    maerz = t("T0", gegen="Abo App", zweck="", datum="2026-03-10T09:00:00+00:00")
    april = t("T1", gegen="Abo App", zweck="", datum="2026-04-10T09:00:00+00:00")
    belege = [b("B0", datum="2026-03-09"), b("B1", datum="2026-04-09"), b("B2", datum="2026-04-05", aussteller="Andere Firma AG")]
    assert ordne_zu([maerz, april], belege, {"T0", "B0"}) == []  # ohne Brücke: zwei Belege im weiten Fenster
    assert ordne_zu([maerz, april], belege, {"T0", "B0"}, bestaetigt=sp.bestaetigte()) == [("T1", "B1", 11900, "name")]

# ==== #167: Beleg mit einem Klick zuordnen (Vorschlagsregel AC-2, regel/bestaetigte AC-7) ===========================
# Kandidat (Schnittstelle der Vorschlagsregel): {sha256, quelle ("anhang" | "mail" | "beleg"), betreff, dateiname,
# datum (Belegdatum, sonst Eingangsdatum, JJJJ-MM-TT), betrag (Cent, Brutto, positiv; None: unbekannt), nummer
# (Rechnungsnummer unnormiert oder None), aussteller (oder None), absender (Name des Absenders oder None)}.
# Ergebnis je Vorschlag: {sha256, quelle, titel, betreff, dateiname, datum, betrag, gruende, tage}.

def k167(sha, datum="2026-12-01", betrag=None, nummer=None, aussteller=None, absender=None, quelle="anhang"):
    return {"sha256": sha, "quelle": quelle, "betreff": "Betreff " + sha, "dateiname": sha + ".pdf", "datum": datum,
            "betrag": betrag, "nummer": nummer, "aussteller": aussteller, "absender": absender}


Z167 = t("Z1", betrag=-11900, datum="2026-12-10T09:00:00+00:00", gegen="Beispiel Werkstatt GmbH",
         zweck="Rechnung RE-2026-118")


def test_167_ac2_reihenfolge_nummer_vor_betrag_vor_name_hoechstens_drei():
    # GIVEN vier passende Kandidaten (Name x2, Betrag, Nummer) und zwei unpassende
    kandidaten = [
        k167("N2", datum="2026-12-08", aussteller="Beispiel Werkstatt GmbH"),            # Name, 2 Tage
        k167("N1", datum="2026-12-09", aussteller="Beispiel Werkstatt GmbH"),            # Name, 1 Tag
        k167("B", datum="2026-11-20", betrag=11900),                                      # Betrag
        k167("NR", datum="2026-11-01", betrag=500, nummer="RE-2026-118"),                 # Nummer, anderer Betrag
        k167("X", datum="2026-12-09", betrag=500, aussteller="Fremde Firma AG"),          # unpassend
        k167("Y", datum="2026-03-01", aussteller="Beispiel Werkstatt GmbH"),              # Name, aber über NACH Tage her
    ]
    # WHEN
    v = zuordnung.vorschlaege(Z167, kandidaten, {})
    # THEN höchstens drei, Nummer vor Betrag vor Name (bei Name: kleinerer Abstand zuerst); unpassende fehlen
    assert [x["sha256"] for x in v] == ["NR", "B", "N1"]
    assert [x["gruende"] for x in v] == [["nummer"], ["betrag"], ["name"]]
    assert [x["tage"] for x in v] == [39, 20, 1]


def test_167_ac2_felder_titel_aus_aussteller_sonst_absender():
    kandidaten = [k167("A", betrag=11900, aussteller="Beispiel Werkstatt GmbH", quelle="beleg"),
                  k167("M", betrag=11900, absender="Erfundener Absender", quelle="mail")]
    v = {x["sha256"]: x for x in zuordnung.vorschlaege(Z167, kandidaten, {})}
    assert v["A"] == {"sha256": "A", "quelle": "beleg", "titel": "Beispiel Werkstatt GmbH", "betreff": "Betreff A",
                      "dateiname": "A.pdf", "datum": "2026-12-01", "betrag": 11900, "gruende": v["A"]["gruende"],
                      "tage": 9}
    assert sorted(v["A"]["gruende"]) == ["betrag", "name"]
    assert v["M"]["titel"] == "Erfundener Absender" and v["M"]["quelle"] == "mail" and v["M"]["gruende"] == ["betrag"]


def test_167_ac2_name_nur_im_fenster_betrag_oder_nummer_auch_ausserhalb():
    # Zahltag 2026-12-10: Name noch NACH Tage nach dem Belegdatum ist erlaubt, einen Tag mehr nicht;
    # VOR_WEIT Tage vor dem Belegdatum ist erlaubt, einen Tag mehr nicht.
    from datetime import date, timedelta

    zahltag = date(2026, 12, 10)
    name = "Beispiel Werkstatt GmbH"
    kandidaten = [k167("NACH-OK", datum=(zahltag - timedelta(days=zuordnung.NACH)).isoformat(), aussteller=name),
                  k167("NACH-ZU", datum=(zahltag - timedelta(days=zuordnung.NACH + 1)).isoformat(), aussteller=name),
                  k167("VOR-OK", datum=(zahltag + timedelta(days=zuordnung.VOR_WEIT)).isoformat(), aussteller=name),
                  k167("VOR-ZU", datum=(zahltag + timedelta(days=zuordnung.VOR_WEIT + 1)).isoformat(), aussteller=name),
                  k167("BETRAG-FERN", datum="2020-01-01", betrag=11900)]
    gruende = {x["sha256"] for x in zuordnung.vorschlaege(Z167, kandidaten, {})}
    assert gruende == {"NACH-OK", "VOR-OK", "BETRAG-FERN"}


def test_167_ac2_gelernter_name_zaehlt_und_leere_eingabe_gibt_nichts():
    gelernt = {zuordnung.normiert("Beispiel Werkstatt GmbH"): {"anderer name ag"}}
    v = zuordnung.vorschlaege(Z167, [k167("G", aussteller="Anderer Name AG")], gelernt)
    assert [(x["sha256"], x["gruende"]) for x in v] == [("G", ["name"])]
    assert zuordnung.vorschlaege(Z167, [k167("G", aussteller="Anderer Name AG")], {}) == []
    assert zuordnung.vorschlaege(Z167, [], {}) == []


def test_167_ac2_gleiche_punkte_dann_abstand_dann_pruefsumme():
    kandidaten = [k167("c", datum="2026-12-05", betrag=11900), k167("b", datum="2026-12-05", betrag=11900),
                  k167("a", datum="2026-12-09", betrag=11900)]
    assert [x["sha256"] for x in zuordnung.vorschlaege(Z167, kandidaten, {})] == ["a", "b", "c"]


def test_167_ac7_nachreichen_regel_manuell_und_bestaetigte_enthaelt_das_paar(tmp_path):
    # GIVEN eine Zuordnung mit Regel "manuell" neben einer "nachgereicht" und einer "name"
    s = zuordnung.Speicher(tmp_path / "bewegungen.sqlite")
    s.speichere({}, [("Z0", "S0", 1, "name")], "2026-12-01T05:17:00+00:00")
    assert s.nachreichen("Z1", "S1", 4990, "2026-12-23T08:00:00+00:00", regel="manuell") is True
    assert s.nachreichen("Z2", "S2", 100, "2026-12-23T08:00:00+00:00") is True
    # THEN die Zeile trägt die Regel, die Vorgabe bleibt "nachgereicht", und #72 lernt aus dem Paar
    assert _zeilen(s.pfad) == [("Z0", "S0", 1, "name", "2026-12-01T05:17:00+00:00"),
                               ("Z1", "S1", 4990, "manuell", "2026-12-23T08:00:00+00:00"),
                               ("Z2", "S2", 100, "nachgereicht", "2026-12-23T08:00:00+00:00")]
    assert ("Z1", "S1") in s.bestaetigte() and ("Z2", "S2") in s.bestaetigte() and ("Z0", "S0") not in s.bestaetigte()


def test_167_ac2_kaputtes_datum_kein_fehler():
    # GIVEN Kandidaten mit nicht lesbarem Datum: der Betrag zählt weiter, der Name nicht (kein Zeitfenster ohne Datum)
    kandidaten = [k167("B", datum="03.12.2026", betrag=11900), k167("N", datum="kaputt", aussteller="Beispiel Werkstatt GmbH")]
    v = zuordnung.vorschlaege(Z167, kandidaten, {})
    assert [(x["sha256"], x["gruende"], x["tage"]) for x in v] == [("B", ["betrag"], None)]


def test_167_ac2_gelernter_name_aus_eindeutig_paar(tmp_path):
    # GIVEN ein bestätigtes Paar mit Regel "eindeutig" (#168): Bankname ↔ Aussteller
    import sqlite3
    from decimal import Decimal

    from belege.auslesen import Angaben

    s = zuordnung.Speicher(tmp_path / "bewegungen.sqlite")
    db = sqlite3.connect(s.pfad)
    db.execute("CREATE TABLE transaktion (finom_id TEXT PRIMARY KEY, gegenpartei TEXT)")
    db.execute("INSERT INTO transaktion VALUES ('Z1', 'Beispiel Bank Name')")
    db.commit()
    db.close()
    s.speichere({"S1": Angaben(quelle="text", art="rechnung", brutto=Decimal("10"), aussteller="Erfundener Aussteller AG",
                               waehrung="EUR")}, [("Z1", "S1", 1000, "eindeutig")], "2026-12-01T05:17:00+00:00")
    # WHEN / THEN lernt lies_freie_belege den Namen daraus
    _, gelernt = zuordnung.lies_freie_belege(s.pfad)
    assert gelernt == {zuordnung.normiert("Beispiel Bank Name"): {"erfundener aussteller ag"}}

# ==== #155: „Kein Beleg nötig“ als Regel je Gegenpartei ==============================================================

def _regel_db(tmp_path):
    from conftest import zahlung, zahlungen_anlegen

    pfad = tmp_path / "daten" / "bewegungen.sqlite"
    zahlungen_anlegen(pfad, [
        zahlung("R-1", "2026-11-30", -10000, "Stadtkasse Beispielstadt", "Vorauszahlung"),
        zahlung("R-2", "2026-11-15", -20000, "STADTKASSE  BEISPIELSTADT", "Vorauszahlung Vorquartal"),
        zahlung("R-BELEG", "2026-11-10", -30000, "Stadtkasse Beispielstadt", "mit Beleg"),
        zahlung("R-ANDERE", "2026-11-20", -490, "Beispielbank AG", "Kontoführung"),
        zahlung("R-LEER", "2026-11-21", -100, None, ""),
    ], ("R-BELEG",))
    return pfad


def _offen(s):
    return [z["finom_id"] for z in s.offene_zahlungen("2026-01-01", "2026-12-31")]


def test_155_ac1_regel_trifft_jede_zahlung_der_gegenpartei_ohne_beleg_andere_bleiben(tmp_path):
    s = zuordnung.Speicher(_regel_db(tmp_path))
    assert _offen(s) == ["R-1", "R-LEER", "R-ANDERE", "R-2"]
    assert s.kein_beleg("R-1", "Zahlung ans Finanzamt", "2026-12-26T08:00:00+00:00", immer=True) is True
    assert _offen(s) == ["R-LEER", "R-ANDERE"]  # R-2 derselben normierten Gegenpartei fällt mit weg
    regeln = s.regeln()
    assert regeln == [{"schluessel": "STADTKASSEBEISPIELSTADT", "name": "Stadtkasse Beispielstadt",
                       "grund": "Zahlung ans Finanzamt", "zeitpunkt": "2026-12-26T08:00:00+00:00"}]


def test_155_ac1_es_wird_nichts_in_einzeleintraege_kopiert(tmp_path):
    pfad = _regel_db(tmp_path)
    s = zuordnung.Speicher(pfad)
    s.kein_beleg("R-1", "Zahlung ans Finanzamt", "2026-12-26T08:00:00+00:00", immer=True)
    db = sqlite3.connect(pfad)
    assert [z[0] for z in db.execute("SELECT finom_id FROM ohne_beleg")] == ["R-1"]
    assert db.execute("SELECT count(*) FROM zuordnung").fetchone() == (1,)
    db.close()


def test_155_ac2_spaetere_zahlung_derselben_gegenpartei_ist_keine_aufgabe(tmp_path):
    from conftest import zahlung

    pfad = _regel_db(tmp_path)
    s = zuordnung.Speicher(pfad)
    s.kein_beleg("R-1", "Zahlung ans Finanzamt", "2026-12-26T08:00:00+00:00", immer=True)
    db = sqlite3.connect(pfad)
    z = zahlung("R-SPAET", "2026-12-20", -5000, "Stadtkasse Beispielstadt", "Vorauszahlung Dezember")
    db.execute("INSERT INTO transaktion (finom_id, datum, betrag, waehrung, richtung, status, gegenpartei, iban, zweck, roh, "
               "erstmals, zuletzt) VALUES (?, ?, ?, 'EUR', 'Outgoing', 'Completed', ?, ?, ?, '{}', 'x', 'x')",
               (z["finom_id"], z["datum"], z["betrag"], z["gegenpartei"], z["iban"], z["zweck"]))
    db.commit()
    db.close()
    assert "R-SPAET" not in _offen(s) and "R-ANDERE" in _offen(s)


def test_155_ac3_zugeordneter_beleg_gilt_vor_der_regel_auch_in_der_uebergabe(tmp_path):
    pfad = _regel_db(tmp_path)
    s = zuordnung.Speicher(pfad)
    s.kein_beleg("R-1", "Zahlung ans Finanzamt", "2026-12-26T08:00:00+00:00", immer=True)
    ohne = zuordnung.lies_ohne_beleg(pfad, "2026-11-01", "2026-11-30")
    assert "R-BELEG" not in [z["finom_id"] for z in ohne]
    assert "R-BELEG" not in _offen(s)  # hat einen Beleg, steht ohnehin nicht unter den offenen


def test_155_ac4_uebergabe_liest_regelzahlungen_mit_grund_ohne_doppelung(tmp_path):
    pfad = _regel_db(tmp_path)
    s = zuordnung.Speicher(pfad)
    s.kein_beleg("R-1", "Zahlung ans Finanzamt", "2026-12-26T08:00:00+00:00", immer=True)
    ohne = zuordnung.lies_ohne_beleg(pfad, "2026-11-01", "2026-11-30")
    assert [(z["finom_id"], z["grund"]) for z in ohne] == [("R-2", "Zahlung ans Finanzamt"),
                                                           ("R-1", "Zahlung ans Finanzamt")]
    # vorhandener Einzeleintrag gilt, keine Doppelung
    s.kein_beleg("R-2", "Anderer Grund", "2026-12-27T08:00:00+00:00")
    ohne = zuordnung.lies_ohne_beleg(pfad, "2026-11-01", "2026-11-30")
    assert [(z["finom_id"], z["grund"]) for z in ohne] == [("R-2", "Anderer Grund"), ("R-1", "Zahlung ans Finanzamt")]
    assert zuordnung.lies_ohne_beleg(pfad, "2026-12-01", "2026-12-31") == []


def test_155_ac5_ohne_namen_keine_regel_und_nichts_geschrieben(tmp_path):
    import pytest

    pfad = _regel_db(tmp_path)
    s = zuordnung.Speicher(pfad)
    with pytest.raises(ValueError, match="ohne-namen"):
        s.kein_beleg("R-LEER", "Bankgebühr", "2026-12-26T08:00:00+00:00", immer=True)
    assert s.regeln() == [] and "R-LEER" in _offen(s)


def test_155_ac1_erste_regel_gewinnt_und_zweiter_einzeleintrag_aendert_nichts(tmp_path):
    s = zuordnung.Speicher(_regel_db(tmp_path))
    assert s.kein_beleg("R-1", "Zahlung ans Finanzamt", "2026-12-26T08:00:00+00:00", immer=True) is True
    assert s.kein_beleg("R-2", "Anderer Grund", "2026-12-26T09:00:00+00:00", immer=True) is True
    assert [(r["name"], r["grund"]) for r in s.regeln()] == [("Stadtkasse Beispielstadt", "Zahlung ans Finanzamt")]


def test_155_ac6_aufheben_loescht_nur_die_regel_einzeleintraege_bleiben(tmp_path):
    s = zuordnung.Speicher(_regel_db(tmp_path))
    s.kein_beleg("R-1", "Zahlung ans Finanzamt", "2026-12-26T08:00:00+00:00", immer=True)
    assert s.regel_aufheben("STADTKASSEBEISPIELSTADT") is True
    assert s.regel_aufheben("STADTKASSEBEISPIELSTADT") is False
    assert s.regeln() == []
    assert _offen(s) == ["R-LEER", "R-ANDERE", "R-2"]  # R-1 bleibt als Einzeleintrag weg


def test_155_ac7_zurueck_mit_immer_nimmt_einzeleintrag_und_regel_ohne_immer_nur_den_eintrag(tmp_path):
    s = zuordnung.Speicher(_regel_db(tmp_path))
    s.kein_beleg("R-1", "Zahlung ans Finanzamt", "2026-12-26T08:00:00+00:00", immer=True)
    assert s.zurueck("R-1") is True
    assert len(s.regeln()) == 1 and _offen(s) == ["R-LEER", "R-ANDERE"]
    s.kein_beleg("R-1", "Zahlung ans Finanzamt", "2026-12-26T08:00:00+00:00")
    assert s.zurueck("R-1", immer=True) is True
    assert s.regeln() == [] and _offen(s) == ["R-1", "R-LEER", "R-ANDERE", "R-2"]


def test_155_ac10_alte_datenbank_ohne_tabelle_verhaelt_sich_wie_bisher_und_nichts_wird_angelegt(tmp_path):
    pfad = _regel_db(tmp_path)
    db = sqlite3.connect(pfad)
    db.execute("DROP TABLE IF EXISTS ohne_beleg_regel")
    db.commit()
    db.close()
    vorher = pfad.read_bytes()
    assert zuordnung.lies_regeln(pfad) == []
    assert [z["finom_id"] for z in zuordnung.lies_offene_zahlungen(pfad, "2026-01-01", "2026-12-31")] == [
        "R-1", "R-LEER", "R-ANDERE", "R-2"]
    assert zuordnung.lies_ohne_beleg(pfad, "2026-01-01", "2026-12-31") == []
    assert pfad.read_bytes() == vorher
    assert zuordnung.lies_regeln(tmp_path / "gibt-es-nicht.sqlite") == []
    assert not (tmp_path / "gibt-es-nicht.sqlite").exists()


# ==== #171: Offener Anhang „Gehört zu einer Zahlung?“ (AC-1: dieselbe Regel, andere Richtung) =========================
# Zahlungen in der Form von `lies_offene_zahlungen` (datum JJJJ-MM-TT); Rückgabe je Zahlung
# {finom_id, gegenpartei, zweck, betrag, datum, gruende, tage}, `tage` = Zahltag − Belegdatum.

def z171(fid, datum, betrag, gegen, zweck=""):
    return {"finom_id": fid, "datum": datum, "betrag": betrag, "gegenpartei": gegen, "zweck": zweck}


def test_171_ac1_zahlungsvorschlaege_reihenfolge_hoechstens_drei_gleich_wie_vorschlaege():
    # GIVEN ein offener Anhang (Beleg vom 01.12., 119,00 €, RE-2026-118, Beispiel Werkstatt GmbH) und Zahlungen ohne Beleg:
    # Nummer im Zweck, gleicher Betrag, passender Name (zweimal), unpassend, Name außerhalb des Zeitfensters
    kandidat = k167("A", datum="2026-12-01", betrag=11900, nummer="RE-2026-118", aussteller="Beispiel Werkstatt GmbH")
    zahlungen = [
        z171("ZM2", "2026-12-09", -800, "Beispiel Werkstatt GmbH"),                     # Name, 8 Tage
        z171("ZX", "2026-12-02", -900, "Fremde Firma AG", "Miete"),                     # unpassend
        z171("ZM1", "2026-12-03", -700, "Beispiel Werkstatt GmbH"),                     # Name, 2 Tage
        z171("ZY", "2026-03-01", -600, "Beispiel Werkstatt GmbH"),                      # Name, aber außerhalb VOR_WEIT
        z171("ZB", "2026-12-05", -11900, "Erfundene Zahlstelle"),                       # Betrag
        z171("ZN", "2026-12-20", -500, "Andere Bank AG", "Rechnung RE-2026-118"),       # Nummer, anderer Betrag
    ]
    # WHEN
    v = zuordnung.zahlungsvorschlaege(kandidat, zahlungen, {})
    # THEN höchstens drei, Nummer vor Betrag vor Name (bei Name kleinerer Abstand zuerst), nur die festgelegten Felder
    assert [x["finom_id"] for x in v] == ["ZN", "ZB", "ZM1"]
    assert [x["gruende"] for x in v] == [["nummer"], ["betrag"], ["name"]]
    assert [x["tage"] for x in v] == [19, 4, 2]
    zn = next(z for z in zahlungen if z["finom_id"] == "ZN")
    assert v[0] == {"finom_id": "ZN", "gegenpartei": "Andere Bank AG", "zweck": "Rechnung RE-2026-118", "betrag": zn["betrag"],
                    "datum": zn["datum"], "gruende": ["nummer"], "tage": 19}
    # THEN genau die Zahlungen, die `vorschlaege` für diesen Anhang ebenfalls vorschlagen würde (gleiche Gründe, gleiche Tage)
    umgekehrt = {z["finom_id"]: zuordnung.vorschlaege(z, [kandidat], {}) for z in zahlungen}
    positiv = {fid for fid, w in umgekehrt.items() if w}
    assert positiv == {"ZN", "ZB", "ZM1", "ZM2"}  # die vierte fällt nur an der Obergrenze heraus
    for x in v:
        assert [(w["sha256"], w["gruende"], w["tage"]) for w in umgekehrt[x["finom_id"]]] == [("A", x["gruende"], x["tage"])]
    # THEN gelernte Namen zählen wie in `vorschlaege`, leere Eingabe gibt nichts
    gelernt = {zuordnung.normiert("Erfundene Zahlstelle"): {"beispiel werkstatt gmbh"}}
    ohne_betrag = k167("G", datum="2026-12-01", aussteller="Beispiel Werkstatt GmbH")
    nur_zahlstelle = [z171("ZG", "2026-12-04", -100, "Erfundene Zahlstelle")]
    assert [(x["finom_id"], x["gruende"]) for x in zuordnung.zahlungsvorschlaege(ohne_betrag, nur_zahlstelle, gelernt)] == [
        ("ZG", ["name"])]
    assert zuordnung.zahlungsvorschlaege(ohne_betrag, nur_zahlstelle, {}) == []
    assert zuordnung.zahlungsvorschlaege(kandidat, [], {}) == []


# ==== #218: Absenderadresse (Domain) zählt wie ein passender Name („Absender passt“), nur im Zeitfenster ===============

def k218(sha, von, datum="2026-12-09", absender="Beispiel Verkehrsverbund Onlineshop"):
    return {**k167(sha, datum=datum, absender=absender), "von": von}


def test_218_ac1_anhang_ohne_betrag_findet_zahlung_ueber_absenderdomain():
    # GIVEN ein offener Anhang ohne Betrag von shop@beispielbahn.de, dessen Anzeigename nicht zur Gegenpartei passt,
    # und am Folgetag zwei Zahlungen an „BeispielBahn Pay“ ohne Beleg, dazu eine fremde Zahlung
    anhang = k218("A", "shop@beispielbahn.de")
    zahlungen = [z171("ZP1", "2026-12-10", -2390, "BeispielBahn Pay"), z171("ZP2", "2026-12-10", -480, "BEISPIELBAHN PAY GMBH"),
                 z171("ZX", "2026-12-10", -900, "Fremde Firma AG")]
    # WHEN
    v = zuordnung.zahlungsvorschlaege(anhang, zahlungen, {})
    # THEN beide Zahlungen erscheinen unter „Gehört zu einer Zahlung?“, Grund „Absender passt“, ein Tag Abstand
    assert sorted((x["finom_id"], x["gruende"], x["tage"]) for x in v) == [("ZP1", ["name"], 1), ("ZP2", ["name"], 1)]
    # THEN in der Gegenrichtung (Vorschläge zur Zahlung) genauso; eine Unterdomain zählt wie die Domain
    assert [w["gruende"] for w in zuordnung.vorschlaege(zahlungen[0], [anhang], {})] == [["name"]]
    unter = k218("U", "rechnung@mail.beispielbahn.de")
    assert [x["finom_id"] for x in zuordnung.zahlungsvorschlaege(unter, zahlungen[:1], {})] == ["ZP1"]
    # THEN ohne Absenderadresse bleibt es wie bisher: kein Vorschlag
    assert zuordnung.zahlungsvorschlaege({**anhang, "von": None}, zahlungen, {}) == []


def test_218_ac2_allgemeine_maildienste_und_versanddienste_zaehlen_nicht():
    # GIVEN Absender bei allgemeinen Mail-Domains oder Versanddiensten und Gegenparteien, deren Name die Domain enthält
    faelle = [("kunde@gmail.com", "Gmail Beispiel Shop"), ("kunde@web.de", "Web Beispiel GmbH"),
              ("kunde@outlook.de", "Outlook Beispiel Gaststätte"), ("kunde@gmx.net", "GMX Beispiel"),
              ("kunde@t-online.de", "T-Online Beispiel"), ("rechnung@sendgrid.net", "Sendgrid Beispiel"),
              ("info@mailchimp.com", "Mailchimp Beispiel"), ("buero@datev.de", "DATEV Beispiel")]
    for von, gegen in faelle:
        # WHEN / THEN kein Vorschlag
        assert zuordnung.zahlungsvorschlaege(k218("A", von, absender=None), [z171("Z", "2026-12-10", -100, gegen)], {}) == [], von


def test_218_ac2_domain_nur_im_zeitfenster_nur_am_wortanfang_und_nicht_zu_kurz():
    zahlung = z171("Z", "2026-12-10", -100, "BeispielBahn Pay")
    # Zeitfenster wie beim Namen: Zahltag 60 Tage vor bis 60 Tage nach dem Belegdatum
    assert zuordnung.zahlungsvorschlaege(k218("A", "shop@beispielbahn.de", datum="2027-02-08"), [zahlung], {})
    assert zuordnung.zahlungsvorschlaege(k218("A", "shop@beispielbahn.de", datum="2026-10-11"), [zahlung], {})
    assert zuordnung.zahlungsvorschlaege(k218("A", "shop@beispielbahn.de", datum="2026-10-10"), [zahlung], {}) == []
    assert zuordnung.zahlungsvorschlaege(k218("A", "shop@beispielbahn.de", datum="2027-02-09"), [zahlung], {}) == []
    assert zuordnung.zahlungsvorschlaege(k218("A", "shop@beispielbahn.de", datum=None), [zahlung], {}) == []
    # Binnenwort mit Großbuchstaben zählt als Wortanfang, mitten im Wort zählt die Domain nicht, ebenso wenig unter vier Zeichen
    stadt = [z171("Z", "2026-12-10", -100, "StadtBeispielbahn Pay")]
    assert zuordnung.zahlungsvorschlaege(k218("A", "shop@beispielbahn.de", absender=None), stadt, {})
    assert zuordnung.zahlungsvorschlaege(k218("A", "info@bahn.de", absender=None), stadt, {}) == []
    assert zuordnung.zahlungsvorschlaege(k218("A", "info@spielbahn.de", absender=None), [zahlung], {}) == []
    assert zuordnung.zahlungsvorschlaege(k218("A", "info@bb.de", absender=None),
                                         [z171("Z", "2026-12-10", -100, "BB Beispiel GmbH")], {}) == []
    # Bindestrich in der Domain ↔ Wörter mit Leerzeichen; Länderendung mit .co.uk
    assert zuordnung.zahlungsvorschlaege(k218("A", "x@beispiel-go.de", absender=None),
                                         [z171("Z", "2026-12-10", -100, "Beispiel Go Laden GmbH")], {})
    assert zuordnung.zahlungsvorschlaege(k218("A", "x@beispielshop.co.uk", absender=None),
                                         [z171("Z", "2026-12-10", -100, "BEISPIELSHOP LTD")], {})


# ==== #170: Suche „Andere Anhänge, Mails und Belege durchsuchen“ (AC-1) =============================================
# `zuordnung.suche(zahlung, kandidaten, frage, ausser)`: Kandidaten wie bei den Vorschlägen, dazu `von` (Absenderadresse
# oder None); `ausser` = Prüfsummen, die fehlen sollen. Ergebnis: Liste der Vorschlags-Felder, `gruende` leer.

def k170(sha, von=None, **kw):
    return {**k167(sha, **kw), "von": von}


def _suche(frage, kandidaten, ausser=()):
    return [x["sha256"] for x in zuordnung.suche(Z167, kandidaten, frage, set(ausser))]


def test_170_ac1_woerter_und_in_absender_adresse_betreff_dateiname_aussteller_nummer():
    kandidaten = [k170("A", absender="Erfundene Bahn", von="service@bahn.beispiel"),
                  k170("B", aussteller="Beispiel Werkstatt GmbH", nummer="RE-2026-118"),
                  k170("C", absender="Anderer Absender", von="info@anders.beispiel")]
    assert _suche("bahn", kandidaten) == ["A"]                      # Absendername
    assert _suche("service@bahn", kandidaten) == ["A"]              # Absenderadresse
    assert _suche("anders.beispiel", kandidaten) == ["C"]
    assert _suche("Betreff B", kandidaten) == ["B"]                 # Betreff, beide Wörter
    assert _suche("b.pdf", kandidaten) == ["B"]                     # Dateiname
    assert _suche("werkstatt", kandidaten) == ["B"]                 # Aussteller
    assert _suche("RE-2026-118", kandidaten) == ["B"]               # Nummer
    assert _suche("bahn werkstatt", kandidaten) == []               # UND: alle Wörter müssen passen


def test_170_ac1_gross_klein_und_satzzeichen_egal():
    kandidaten = [k170("A", aussteller="Beispiel Werkstatt GmbH")]
    assert _suche("BEISPIEL-WERKSTATT, gmbh!", kandidaten) == ["A"]


def test_170_ac1_betrag_in_cent_gleich():
    kandidaten = [k170("A", betrag=11900), k170("B", betrag=11950), k170("C", betrag=None)]
    assert _suche("119", kandidaten) == ["A"]
    assert _suche("119,00", kandidaten) == ["A"]
    assert _suche("119.5", kandidaten) == ["B"]
    assert _suche("1190", kandidaten) == []


def test_170_ac1_zu_kurz_leer_und_ausser_fehlt():
    kandidaten = [k170("A", absender="Erfundene Bahn"), k170("B", absender="Erfundene Bahn")]
    assert _suche("", kandidaten) == [] and _suche("   ", kandidaten) == [] and _suche("e", kandidaten) == []
    assert _suche("bahn", kandidaten, ausser={"A"}) == ["B"]


def test_170_ac1_sortiert_nach_abstand_dann_pruefsumme_hoechstens_zehn_felder_wie_vorschlaege():
    kandidaten = [k170("c", datum="2026-12-05", absender="Bahn"), k170("b", datum="2026-12-05", absender="Bahn"),
                  k170("a", datum="2026-12-09", absender="Bahn"), k170("ohne", datum="", absender="Bahn")]
    assert _suche("bahn", kandidaten) == ["a", "b", "c", "ohne"]  # ohne lesbares Datum zuletzt
    viele = [k170(f"k{i:02d}", datum="2026-12-01", absender="Bahn") for i in range(15)]
    assert _suche("bahn", viele) == [f"k{i:02d}" for i in range(10)]
    v = zuordnung.suche(Z167, [k170("A", absender="Bahn", betrag=5, datum="2026-12-01")], "bahn", set())[0]
    assert v == {"sha256": "A", "quelle": "anhang", "titel": "Bahn", "betreff": "Betreff A", "dateiname": "A.pdf",
                 "datum": "2026-12-01", "betrag": 5, "gruende": [], "tage": 9}


def test_170_ac1_kandidat_ohne_von_und_kaputtes_datum_kein_fehler():
    assert _suche("bahn", [k167("A", absender="Bahn"), k170("B", absender="Bahn", datum="kaputt")]) == ["A", "B"]


# ==== #203: Zahlungen an Finanzbehörden automatisch „Kein Beleg nötig“, wirksam beim Lesen ==========================

def _finanzamt_db(tmp_path, zusatz=(), zugeordnet=("Z-BELEG",)):
    from conftest import zahlung, zahlungen_anlegen

    pfad = tmp_path / "daten" / "bewegungen.sqlite"
    zahlungen_anlegen(pfad, [
        zahlung("F-AUS", "2026-11-10", -50000, "Finanzamt Musterstadt", "Umsatzsteuer Voranmeldung Oktober"),
        zahlung("F-EIN", "2026-11-12", 12000, "Finanzamt Musterstadt", "Erstattung"),
        zahlung("S-BER", "2026-11-14", -30000, "Muster Steuerberatung GmbH", "Rechnung 12"),
        zahlung("L-LIEF", "2026-11-16", -11900, "Beispiel Software GmbH", "Rechnung 77"),
        zahlung("Z-BELEG", "2026-11-18", -5000, "Beispiel Hosting GmbH", "Rechnung 5"),
        *zusatz,
    ], zugeordnet)
    return pfad


def _offen_203(pfad):
    return [z["finom_id"] for z in zuordnung.lies_offene_zahlungen(pfad, "2026-10-01", "2026-12-31")]


def _ohne_203(pfad):
    return [(z["finom_id"], z["grund"], z.get("regel")) for z in zuordnung.lies_ohne_beleg(pfad, "2026-10-01", "2026-12-31")]


def _schalter_203(pfad, aus: bool):
    """Schalter wie in der Spec festgelegt: Zeile `finanzamt` in `automatik_aus` heißt ausgeschaltet."""
    db = sqlite3.connect(pfad)
    db.execute("CREATE TABLE IF NOT EXISTS automatik_aus (art TEXT PRIMARY KEY, zeitpunkt TEXT NOT NULL, programm TEXT NOT NULL)")
    if aus:
        db.execute("INSERT OR IGNORE INTO automatik_aus VALUES ('finanzamt', '2026-12-27T08:00:00+00:00', 'test')")
    else:
        db.execute("DELETE FROM automatik_aus WHERE art = 'finanzamt'")
    db.commit()
    db.close()


AUTOMATISCH_203 = [("F-AUS", "Zahlung ans Finanzamt", "automatisch"), ("F-EIN", "Erstattung vom Finanzamt", "automatisch")]


def test_203_ac4_finanzamt_zahlungen_sind_nicht_offen_andere_schon(tmp_path):
    pfad = _finanzamt_db(tmp_path)
    vorher = pfad.read_bytes()
    assert _offen_203(pfad) == ["L-LIEF", "S-BER"]
    assert pfad.read_bytes() == vorher  # nur lesend, nichts je Zahlung gespeichert
    db = sqlite3.connect(pfad)
    assert db.execute("SELECT count(*) FROM ohne_beleg").fetchone() == (0,)
    assert "automatik_aus" not in {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    db.close()


def test_203_ac5_uebergabe_fuehrt_finanzamt_zahlungen_mit_grund_und_regel_automatisch(tmp_path):
    pfad = _finanzamt_db(tmp_path)
    assert _ohne_203(pfad) == AUTOMATISCH_203
    eintrag = zuordnung.lies_ohne_beleg(pfad, "2026-10-01", "2026-12-31")[0]
    assert {k: eintrag[k] for k in ("finom_id", "datum", "betrag", "gegenpartei", "zweck")} == {
        "finom_id": "F-AUS", "datum": "2026-11-10", "betrag": -50000, "gegenpartei": "Finanzamt Musterstadt",
        "zweck": "Umsatzsteuer Voranmeldung Oktober"}
    assert "zeitpunkt" in eintrag
    assert zuordnung.lies_ohne_beleg(pfad, "2026-12-01", "2026-12-31") == []  # nur der Zeitraum


def test_203_ac6_beleg_deckung_und_einzeleintrag_gehen_vor(tmp_path):
    from conftest import zahlung

    pfad = _finanzamt_db(tmp_path, zusatz=[
        zahlung("F-BELEG", "2026-11-20", -40000, "Finanzamt Musterstadt", "Lohnsteuer Oktober"),
        zahlung("F-EINZEL", "2026-11-21", -700, "Finanzamt Musterstadt", "Säumniszuschlag"),
        zahlung("F-DATEV", "2026-11-22", -9000, "Finanzamt Musterstadt", "Umsatzsteuer September"),
    ], zugeordnet=("Z-BELEG", "F-BELEG"))
    s = zuordnung.Speicher(pfad)
    assert s.kein_beleg("F-EINZEL", "Bankgebühr", "2026-12-23T08:00:00+00:00") is True
    s.decke([("F-DATEV", "D-DATEV", 9000, "name")], "2026-12-01T05:17:00+00:00")
    ohne = _ohne_203(pfad)
    assert [x for x in ohne if x[2] == "automatisch"] == AUTOMATISCH_203
    assert ("F-EINZEL", "Bankgebühr", None) in ohne
    assert not {"F-BELEG", "F-DATEV"} & {x[0] for x in ohne}
    assert not {"F-BELEG", "F-EINZEL", "F-DATEV"} & set(_offen_203(pfad))


def test_203_ac7_ausgeschaltet_stehen_sie_wieder_offen_eingeschaltet_wie_vorher(tmp_path):
    pfad = _finanzamt_db(tmp_path)
    _schalter_203(pfad, aus=True)
    assert _offen_203(pfad) == ["L-LIEF", "S-BER", "F-EIN", "F-AUS"]
    assert _ohne_203(pfad) == []
    _schalter_203(pfad, aus=False)
    assert _offen_203(pfad) == ["L-LIEF", "S-BER"]
    assert _ohne_203(pfad) == AUTOMATISCH_203


def test_226_beiwort_online_allein_ordnet_keinen_anhang_zu():
    # Erfundenes Paar: nur das Beiwort „online“ verbindet Anzeigename und Gegenpartei
    z = t("Z226", betrag=-5000, datum="2026-12-10T09:00:00+00:00", gegen="MUSTER ONLINE GMBH")
    assert zuordnung.vorschlaege(z, [k167("O", aussteller="Beispielbahn Onlineshop")], {}) == []


def test_226_unterscheidendes_wort_bleibt_treffer_trotz_beiwort():
    z = t("Z226", betrag=-5000, datum="2026-12-10T09:00:00+00:00", gegen="MUSTER ONLINE GMBH")
    v = zuordnung.vorschlaege(z, [k167("M", aussteller="Muster Versand")], {})
    assert [(x["sha256"], x["gruende"]) for x in v] == [("M", ["name"])]


# ==== #219: Offener Anhang sagt, ob eine Zahlung im Konto ihn braucht (AC-1 bis AC-3) ==============================
# `lies_belegte_zahlungen(pfad, ab, bis)` liest zugeordnete Zahlungen mit dem `sha256` und den Angaben ihres Belegs;
# `belegt_mit(kandidat, belegte, gelernt)` sucht darunter die, deren Beleg erkennbar dasselbe Dokument ist wie der
# offene Anhang `kandidat` (Felder wie `dienst._kandidaten`). Alle Daten erfunden.

def _angaben_219(nummer=None, brutto="118.00", datum="2026-11-03", aussteller="Beispiel Werkstatt GmbH"):
    return Angaben(quelle="text", art="rechnung", rechnungsnummer=nummer, brutto=None if brutto is None else Decimal(brutto),
                   datum=datum, aussteller=aussteller, waehrung="EUR")


def _belegte_db_219(pfad, eintraege, offen=()):
    """`eintraege`: (zahlung, sha256, Angaben oder None); jede wird mit Regel „name“ zugeordnet, Angaben (falls da) in
    `beleg_angaben`. `offen`: weitere Zahlungen ohne Zuordnung."""
    from conftest import zahlungen_anlegen

    zahlungen_anlegen(pfad, [z for z, _, _ in eintraege] + list(offen))
    zuordnung.Speicher(pfad).speichere({s: a for _, s, a in eintraege if a is not None},
                                       [(z["finom_id"], s, abs(z["betrag"]), "name") for z, s, _ in eintraege],
                                       "2026-12-01T05:17:00+00:00")
    return pfad


def _kandidat_219(nummer=None, betrag=11800, datum="2026-11-03", aussteller="Beispiel Werkstatt GmbH"):
    return {"sha256": "A-OFFEN", "quelle": "anhang", "betreff": "Ihre Rechnung", "dateiname": "rechnung-118-kopie.pdf",
            "datum": datum, "betrag": betrag, "nummer": nummer, "aussteller": aussteller, "absender": None, "von": None}


def _belegte_219(tmp_path, eintraege):
    pfad = _belegte_db_219(tmp_path / "bewegungen.sqlite", eintraege)
    return zuordnung.lies_belegte_zahlungen(pfad, "2026-01-01", "2026-12-31")


def test_219_ac1_belegte_zahlungen_nur_im_zeitraum_mit_angaben(tmp_path):
    from conftest import zahlung

    pfad = tmp_path / "daten" / "bewegungen.sqlite"
    _belegte_db_219(pfad, [
        (zahlung("Z-IM", "2026-11-20", -11800, "Beispiel Werkstatt GmbH", "Rechnung RE-2026-118"), "S-IM",
         _angaben_219("RE-2026-118")),
        (zahlung("Z-VOR", "2026-09-15", -11800, "Beispiel Werkstatt GmbH", "Rechnung RE-2026-090"), "S-VOR",
         _angaben_219("RE-2026-090", datum="2026-09-12")),
        (zahlung("Z-NACH", "2026-12-20", -11800, "Beispiel Werkstatt GmbH", "Rechnung RE-2026-131"), "S-NACH",
         _angaben_219("RE-2026-131", datum="2026-12-18")),
        (zahlung("Z-OHNE", "2026-11-22", -2500, "Beispiel Druckerei", "Auftrag 77"), "S-OHNE", None),
        (zahlung("Z-USD", "2026-11-23", -3000, "Beispiel Cloud Inc.", "Abo", waehrung="USD"), "S-USD",
         _angaben_219("INV-3000", brutto="30.00")),
        (zahlung("Z-PENDING", "2026-11-24", -4000, "Beispiel Versand", "Paket", status="Pending"), "S-PENDING",
         _angaben_219("VS-4000", brutto="40.00")),
        (zahlung("Z-KAPUTT", "2026-11-26", -5000, "Beispiel Laden", "Einkauf"), "S-KAPUTT",
         _angaben_219("LA-5000", brutto="50.00")),
    ], offen=[zahlung("Z-OFFEN", "2026-11-25", -11800, "Beispiel Werkstatt GmbH", "Rechnung RE-2026-119")])
    db = sqlite3.connect(pfad)
    db.execute("UPDATE beleg_angaben SET angaben = '{kaputt' WHERE sha256 = 'S-KAPUTT'")  # beschädigter Zwischenstand
    db.commit()
    db.close()
    vorher = pfad.read_bytes()
    belegte = zuordnung.lies_belegte_zahlungen(pfad, "2026-10-01", "2026-12-16")
    assert [z["finom_id"] for z in belegte] == ["Z-IM"]
    z = belegte[0]
    assert {f: z[f] for f in ("finom_id", "datum", "betrag", "gegenpartei", "zweck", "sha256")} == {
        "finom_id": "Z-IM", "datum": "2026-11-20", "betrag": -11800, "gegenpartei": "Beispiel Werkstatt GmbH",
        "zweck": "Rechnung RE-2026-118", "sha256": "S-IM"}
    assert z["angaben"].rechnungsnummer == "RE-2026-118" and z["angaben"].brutto == Decimal("118.00")
    assert z["angaben"].datum == "2026-11-03"
    assert pfad.read_bytes() == vorher  # nur lesend
    # Grenzen ab und bis gelten einschließlich
    assert [z["finom_id"] for z in zuordnung.lies_belegte_zahlungen(pfad, "2026-11-20", "2026-11-20")] == ["Z-IM"]


def test_219_ac1_ohne_datei_oder_tabelle_zuordnung_leer_und_legt_nichts_an(tmp_path):
    from conftest import zahlung, zahlungen_anlegen

    pfad = tmp_path / "daten" / "bewegungen.sqlite"
    assert zuordnung.lies_belegte_zahlungen(pfad, "2026-01-01", "2026-12-31") == []
    assert not pfad.exists() and not pfad.parent.exists()
    zahlungen_anlegen(pfad, [zahlung("Z1", "2026-11-20", -11800)])  # nur `transaktion`, keine `zuordnung`
    db = sqlite3.connect(pfad)
    vorher = {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    db.close()
    assert "zuordnung" not in vorher
    assert zuordnung.lies_belegte_zahlungen(pfad, "2026-01-01", "2026-12-31") == []
    db = sqlite3.connect(pfad)
    tabellen = {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    db.close()
    assert tabellen == vorher  # nichts angelegt


def test_219_ac2_gleiche_rechnungsnummer_ist_belegt_mit_dem_sha256_des_belegs(tmp_path):
    from conftest import zahlung

    # GIVEN eine zugeordnete Zahlung, deren Beleg die Nummer RE-2026-118 trägt (Datum weicht ab, die Nummer entscheidet)
    belegte = _belegte_219(tmp_path, [
        (zahlung("Z-118", "2026-11-05", -11800, "Beispiel Werkstatt GmbH", "Rechnung RE-2026-118"), "S-118",
         _angaben_219("RE-2026-118", datum="2026-11-04"))])
    # WHEN belegt_mit für einen offenen Anhang mit derselben Nummer läuft, THEN diese Zahlung mit dem sha256 ihres Belegs
    treffer = zuordnung.belegt_mit(_kandidat_219("RE-2026-118"), belegte, {})
    assert treffer is not None
    assert (treffer["finom_id"], treffer["sha256"]) == ("Z-118", "S-118")
    # THEN auch mit anders geschriebener Nummer (normiert)
    treffer = zuordnung.belegt_mit(_kandidat_219("RE 2026/118"), belegte, {})
    assert treffer is not None and treffer["sha256"] == "S-118"


def test_219_ac2_monatsrechnung_mit_anderer_nummer_und_anderem_datum_ist_nicht_belegt(tmp_path):
    from conftest import zahlung

    # GIVEN der Beleg der zugeordneten Zahlung hat gleichen Betrag und Namen, aber andere Nummer und anderes Datum
    belegte = _belegte_219(tmp_path, [
        (zahlung("Z-107", "2026-10-05", -11800, "Beispiel Werkstatt GmbH", "Rechnung RE-2026-107"), "S-107",
         _angaben_219("RE-2026-107", datum="2026-10-03"))])
    assert len(belegte) == 1
    # WHEN belegt_mit läuft, THEN nichts
    assert zuordnung.belegt_mit(_kandidat_219("RE-2026-118"), belegte, {}) is None


def test_219_ac2_zu_kurze_gleiche_nummer_reicht_nicht(tmp_path):
    from conftest import zahlung

    # GIVEN Nummer kürzer als MIN_NUMMER, gleicher Betrag, anderes Datum
    belegte = _belegte_219(tmp_path, [
        (zahlung("Z-K", "2026-10-05", -11800, "Beispiel Werkstatt GmbH", "Rechnung 7"), "S-K",
         _angaben_219("7", datum="2026-10-03"))])
    assert len(belegte) == 1
    assert zuordnung.belegt_mit(_kandidat_219("7"), belegte, {}) is None


def test_361_spaete_rechnung_gilt_neben_einem_eigenbeleg_nicht_als_doppelt(tmp_path):
    from conftest import zahlung

    # Der Eigenbeleg ist nur Ersatz: kommt die echte Rechnung doch noch, darf BuHa nicht zum Weglassen raten
    eigen = _angaben_219(None, brutto="49.00", datum="2026-11-10", aussteller="Anderer Händler KG")
    eigen.hinweis = "eigenbeleg"
    assert _belegte_219(tmp_path, [(zahlung("Z-B", "2026-11-10", -4900, "Anderer Händler KG", "Kartenzahlung"), "S-B", eigen)]) == []


def test_219_ac3_gleicher_betrag_und_gleiches_datum_ohne_nummer_ist_belegt(tmp_path):
    from conftest import zahlung

    # GIVEN Anhang und Beleg der zugeordneten Zahlung: 49,00 € vom 10.11., beide ohne Nummer
    belegte = _belegte_219(tmp_path, [
        (zahlung("Z-B", "2026-11-12", -4900, "Anderer Händler KG", "Kartenzahlung"), "S-B",
         _angaben_219(None, brutto="49.00", datum="2026-11-10", aussteller="Anderer Händler KG"))])
    # WHEN belegt_mit läuft, THEN gilt die Zahlung als belegt
    treffer = zuordnung.belegt_mit(_kandidat_219(None, betrag=4900, datum="2026-11-10"), belegte, {})
    assert treffer is not None and (treffer["finom_id"], treffer["sha256"]) == ("Z-B", "S-B")
    # THEN mit anderem Datum (Monatsrechnung gleichen Betrags) nicht
    assert zuordnung.belegt_mit(_kandidat_219(None, betrag=4900, datum="2026-12-10"), belegte, {}) is None


def test_219_ac3_mehrere_belegte_der_beste_rang_nach_bewerte(tmp_path):
    from conftest import zahlung

    # GIVEN zwei belegte Zahlungen, beide 49,00 € vom 10.11. ohne Nummer; nur Z-A nennt auch den Namen (höherer Rang)
    belegte = _belegte_219(tmp_path, [
        (zahlung("Z-B", "2026-11-11", -4900, "Anderer Händler KG", "Kartenzahlung"), "S-B",
         _angaben_219(None, brutto="49.00", datum="2026-11-10", aussteller="Anderer Händler KG")),
        (zahlung("Z-A", "2026-11-12", -4900, "Beispiel Werkstatt GmbH", "Kartenzahlung"), "S-A",
         _angaben_219(None, brutto="49.00", datum="2026-11-10"))])
    # WHEN belegt_mit läuft, THEN die mit dem besten Rang (Betrag und Name vor nur Betrag)
    treffer = zuordnung.belegt_mit(_kandidat_219(None, betrag=4900, datum="2026-11-10"), belegte, {})
    assert treffer is not None and (treffer["finom_id"], treffer["sha256"]) == ("Z-A", "S-A")


def test_219_ac3_gleicher_rang_entscheidet_die_finom_id(tmp_path):
    from conftest import zahlung

    belegte = _belegte_219(tmp_path, [
        (zahlung("Z-D", "2026-11-11", -4900, "Beispiel Werkstatt GmbH", "Kartenzahlung"), "S-D",
         _angaben_219(None, brutto="49.00", datum="2026-11-10")),
        (zahlung("Z-C", "2026-11-11", -4900, "Beispiel Werkstatt GmbH", "Kartenzahlung"), "S-C",
         _angaben_219(None, brutto="49.00", datum="2026-11-10"))])
    treffer = zuordnung.belegt_mit(_kandidat_219(None, betrag=4900, datum="2026-11-10"), belegte, {})
    assert treffer is not None and treffer["finom_id"] == "Z-C"


def test_246_monatsabo_bei_datev_neuer_aussteller_limited_deckt_die_zahlung():
    """Gleicher Betrag jeden Monat, ältere Rechnungen ohne Zahlung im Bestand: „eindeutig“ greift nicht, nur der Name des
    neuen Ausstellers verbindet."""
    from conftest import text_pdf
    from belege.erkennung import Regeln
    zeilen = ["ABCD1234 0001 · €10.00 due December 10, 2026 Page 1 of 1", "Invoice", "Invoice number ABCD1234 0001",
              "Date of issue December 10, 2026", "Beispiel Europe, Limited", "1 Example Street", "Bill to", "Muster GmbH",
              "Musterweg 1", "12345 Musterstadt", "Beispiel Abo 1 €10.00 €10.00", "Total €10.00"]
    neu = zuordnung.lies(text_pdf(zeilen), "Invoice-ABCD1234-0001.pdf", Regeln(empfaenger=["Muster"]))
    alt = [(f"D{m}", Angaben(art="rechnung", rechnungsnummer=f"X-{m}", datum=f"2026-{m:02d}-10", aussteller="Beispiel, PBC",
                             empfaenger="Muster", brutto=Decimal("10.00"), waehrung="EUR")) for m in (8, 9, 10, 11)]
    zahlung = lambda fid, tag: {"finom_id": fid, "datum": f"2026-{tag}T09:00:00Z", "betrag": -1000, "waehrung": "EUR",
                                "status": "Completed", "gegenpartei": "BEISPIEL* ABO SUB", "zweck": ""}
    zahlungen = [zahlung("Z10", "10-11"), zahlung("Z11", "11-11"), zahlung("Z12", "12-11")]  # D8, D9: Zahlung vor dem Start
    assert zuordnung.ordne_datev_zu(zahlungen, [], [*alt, ("D12", neu)], {"Z10", "D10", "Z11", "D11"}) == \
        [("Z12", "D12", 1000, "name")]


# ==== #248: Regel „Kein Beleg nötig“ hängt am Konto (docs/specs/fast/hinweis-entscheidungen.md, AC-1 bis AC-3) ========
# Erfundene Konten: DE00 1234 5678 9012 3456 78 (Erika Muster in drei Schreibweisen) und DE00987654321098765432.

KONTO_248 = "DE00123456789012345678"
ANDERES_KONTO_248 = "DE00987654321098765432"
JETZT_248 = "2026-12-27T08:00:00+00:00"
PRIVAT_248 = "Privat (Gesellschafter)"


def _konto_db_248(tmp_path, zusatz=()):
    from conftest import zahlung, zahlungen_anlegen

    pfad = tmp_path / "daten" / "bewegungen.sqlite"
    zahlungen_anlegen(pfad, [
        zahlung("K-1", "2026-11-30", -50000, "Erika Muster", "Gesellschafterdarlehen", iban="DE00 1234 5678 9012 3456 78"),
        zahlung("K-2", "2026-11-20", -30000, "E. Muster", "Darlehen Rate", iban=KONTO_248),
        zahlung("K-3", "2026-11-10", -20000, "Muster Erika", "Darlehen Rate", iban="DE00 1234 5678 9012 3456 78"),
        zahlung("K-ANDERS", "2026-11-25", -1000, "Erika Muster", "Erstattung", iban=ANDERES_KONTO_248),
        *zusatz])
    return pfad


def _einlesen_248(pfad, z):
    """Eine danach eingelesene Zahlung (wie der tägliche Lauf sie in `transaktion` schreibt)."""
    db = sqlite3.connect(pfad)
    db.execute("INSERT INTO transaktion (finom_id, datum, betrag, waehrung, richtung, status, gegenpartei, iban, zweck, roh, "
               "erstmals, zuletzt) VALUES (?, ?, ?, 'EUR', 'Outgoing', 'Completed', ?, ?, ?, '{}', 'x', 'x')",
               (z["finom_id"], z["datum"], z["betrag"], z["gegenpartei"], z["iban"], z["zweck"]))
    db.commit()
    db.close()


def test_ac1_kontoregel_gilt_fuer_alle_schreibweisen_des_kontos_248(tmp_path):
    """AC-1: GIVEN drei Zahlungen vom Konto DE00 1234 5678 9012 3456 78 unter „Erika Muster“, „E. Muster“ und „Muster
    Erika“ und eine Zahlung „Erika Muster“ von einem anderen Konto / WHEN „Kein Beleg nötig“ mit `immer` zur ersten /
    THEN genau die Regel `iban:DE00123456789012345678` mit Name „Erika Muster“, die beiden anderen Zahlungen dieses
    Kontos sind nicht mehr offen, die Zahlung vom anderen Konto bleibt offen."""
    s = zuordnung.Speicher(_konto_db_248(tmp_path))
    assert _offen(s) == ["K-1", "K-ANDERS", "K-2", "K-3"]
    assert s.kein_beleg("K-1", PRIVAT_248, JETZT_248, immer=True) is True
    assert s.regeln() == [{"schluessel": "iban:" + KONTO_248, "name": "Erika Muster", "grund": PRIVAT_248,
                           "zeitpunkt": JETZT_248}]
    assert _offen(s) == ["K-ANDERS"]


def test_ac1_spaeter_eingelesene_zahlung_des_kontos_mit_neuer_schreibweise_ist_nicht_offen_248(tmp_path):
    """AC-1: GIVEN die Kontoregel aus „Kein Beleg nötig“ mit `immer` / WHEN danach eine Zahlung desselben Kontos mit
    neuer Schreibweise eingelesen wird / THEN erscheint sie nicht als offen, die Zahlung vom anderen Konto schon."""
    from conftest import zahlung

    pfad = _konto_db_248(tmp_path)
    s = zuordnung.Speicher(pfad)
    s.kein_beleg("K-1", PRIVAT_248, JETZT_248, immer=True)
    _einlesen_248(pfad, zahlung("K-NEU", "2026-12-05", -10000, "MUSTER, ERIKA DR.", "Darlehen Dezember",
                                iban="DE00 1234 5678 9012 3456 78"))
    assert "K-NEU" not in _offen(s) and _offen(s) == ["K-ANDERS"]


@pytest.mark.parametrize("iban", [None, "", "DE00 12", "DE00-1234-5678-9012-3456-78"])
def test_ac2_ohne_gueltige_iban_regel_wie_bisher_nach_namen_248(tmp_path, iban):
    """AC-2: GIVEN eine Zahlung ohne (gültige) IBAN / WHEN „Kein Beleg nötig“ mit `immer` / THEN entsteht wie bisher die
    Regel unter dem normierten Namen, und sie trifft dieselbe Gegenpartei auch ohne IBAN."""
    from conftest import zahlung

    pfad = _konto_db_248(tmp_path, zusatz=(zahlung("N-1", "2026-11-28", -700, "Beispiel Kiosk", "Kaffee", iban=iban),
                                           zahlung("N-2", "2026-11-27", -800, "BEISPIEL  KIOSK", "Kaffee")))
    s = zuordnung.Speicher(pfad)
    assert s.kein_beleg("N-1", "Bankgebühr", JETZT_248, immer=True) is True
    assert [(r["schluessel"], r["name"]) for r in s.regeln()] == [("BEISPIELKIOSK", "Beispiel Kiosk")]
    assert "N-2" not in _offen(s) and "K-2" in _offen(s)


def test_ac2_zurueck_mit_immer_loescht_die_kontoregel_248(tmp_path):
    """AC-2: GIVEN die Kontoregel aus „Kein Beleg nötig“ mit `immer` zu K-1 / WHEN `zurueck(K-1, immer=True)` / THEN ist
    die Kontoregel weg, und alle Zahlungen des Kontos sind wieder offen."""
    s = zuordnung.Speicher(_konto_db_248(tmp_path))
    s.kein_beleg("K-1", PRIVAT_248, JETZT_248, immer=True)
    assert [r["schluessel"] for r in s.regeln()] == ["iban:" + KONTO_248] and _offen(s) == ["K-ANDERS"]
    assert s.zurueck("K-1", immer=True) is True
    assert s.regeln() == []
    assert _offen(s) == ["K-1", "K-ANDERS", "K-2", "K-3"]


def test_ac2_kontoregel_aufheben_ueber_den_schluessel_248(tmp_path):
    """AC-2 (Aufheben unverändert): GIVEN die Kontoregel / WHEN `regel_aufheben("iban:…")` / THEN ist sie weg, und K-2
    und K-3 sind wieder offen (K-1 bleibt als Einzeleintrag erledigt)."""
    s = zuordnung.Speicher(_konto_db_248(tmp_path))
    s.kein_beleg("K-1", PRIVAT_248, JETZT_248, immer=True)
    assert s.regel_aufheben("iban:" + KONTO_248) is True
    assert s.regeln() == [] and _offen(s) == ["K-ANDERS", "K-2", "K-3"]


def test_ac3_uebergabe_liest_alle_zahlungen_des_kontos_mit_grund_und_zeitpunkt_der_regel_248(tmp_path):
    """AC-3: GIVEN eine Kontoregel / WHEN die Übergabe der Zahlungen ohne Beleg gelesen wird / THEN stehen alle Zahlungen
    des Kontos mit Grund und Zeitpunkt der Regel darin, auch die mit anderer Schreibweise; das andere Konto nicht."""
    pfad = _konto_db_248(tmp_path)
    s = zuordnung.Speicher(pfad)
    s.kein_beleg("K-1", PRIVAT_248, JETZT_248, immer=True)
    ohne = zuordnung.lies_ohne_beleg(pfad, "2026-11-01", "2026-11-30")
    assert [(z["finom_id"], z["gegenpartei"], z["grund"], z["zeitpunkt"]) for z in ohne] == [
        ("K-3", "Muster Erika", PRIVAT_248, JETZT_248), ("K-2", "E. Muster", PRIVAT_248, JETZT_248),
        ("K-1", "Erika Muster", PRIVAT_248, JETZT_248)]


def test_ac3_konto_vor_name_bei_grund_und_zeitpunkt_248(tmp_path):
    """AC-3: GIVEN eine ältere Namensregel „E. Muster“ (Zahlung ohne IBAN) und danach die Kontoregel / WHEN die Übergabe
    gelesen wird / THEN trägt K-2 („E. Muster“ vom Konto) Grund und Zeitpunkt der Kontoregel."""
    from conftest import zahlung

    pfad = _konto_db_248(tmp_path, zusatz=(zahlung("N-E", "2026-10-15", -500, "E. Muster", "Bar"),))
    s = zuordnung.Speicher(pfad)
    s.kein_beleg("N-E", "Bankgebühr", "2026-12-26T08:00:00+00:00", immer=True)
    s.kein_beleg("K-1", PRIVAT_248, JETZT_248, immer=True)
    ohne = {z["finom_id"]: (z["grund"], z["zeitpunkt"]) for z in zuordnung.lies_ohne_beleg(pfad, "2026-11-01", "2026-11-30")}
    assert ohne["K-2"] == (PRIVAT_248, JETZT_248)


def _serie_246(nummer, datum, aussteller, brutto="19.00", waehrung="USD"):
    return Angaben(art="rechnung", rechnungsnummer=nummer, datum=datum, aussteller=aussteller, empfaenger="Muster",
                   brutto=Decimal(brutto), waehrung=waehrung)


def _zahlung_246(fid, tag, betrag=-1826, gegenpartei="SKYLARK AI"):
    return {"finom_id": fid, "datum": f"2026-{tag}T13:00:00Z", "betrag": betrag, "waehrung": "EUR", "status": "Completed",
            "gegenpartei": gegenpartei, "zweck": ""}


def test_246_neuer_rechtstraeger_in_derselben_rechnungsserie_deckt_die_fremdwaehrungszahlung():
    """Die Bank nennt die Marke, die Rechnungen seit einem Monat einen anderen Rechtsträger; die älteren Rechnungen derselben
    Nummernserie tragen noch den Markennamen. In USD greift ohne Namen keine Regel (#137)."""
    alt = [(f"D{m}", _serie_246(f"QWERTZUI-000{m - 5}", f"2026-{m:02d}-03", "SKYLARK AI PTE. LTD.")) for m in (7, 8)]
    neu = [(f"D{m}", _serie_246(f"QWERTZUI-000{m - 5}", f"2026-{m:02d}-03", "BRIGHTFIELD PRIVATE LIMITED")) for m in (10, 11, 12)]
    zahlungen = [_zahlung_246("Z10", "10-03", -1756), _zahlung_246("Z11", "11-03", -1764), _zahlung_246("Z12", "12-03")]
    assert zuordnung.ordne_datev_zu(zahlungen, [], [*alt, *neu], set()) == \
        [("Z10", "D10", 1756, "name"), ("Z11", "D11", 1764, "name"), ("Z12", "D12", 1826, "name")]


def test_246_kurze_gemeinsame_vorsilbe_verbindet_keine_fremden_aussteller():
    """„INV-…“ nutzen viele Lieferanten: nur eine lange Buchstaben-Vorsilbe (Serie eines Kontos) verbindet Aussteller."""
    belege = [("D1", _serie_246("INV-0001", "2026-11-01", "SKYLARK AI PTE. LTD.")),
              ("D2", _serie_246("INV-0002", "2026-12-01", "BRIGHTFIELD PRIVATE LIMITED"))]
    assert zuordnung.ordne_datev_zu([_zahlung_246("Z12", "12-03")], [], belege, set()) == []


def test_246_serie_ohne_namenstreffer_bleibt_offen():
    """Verbindet die Serie nur Aussteller, deren keiner den Banknamen trägt, entsteht kein Paar."""
    belege = [("D1", _serie_246("QWERTZUI-0001", "2026-11-03", "NORDWIND LTD.")),
              ("D2", _serie_246("QWERTZUI-0002", "2026-12-03", "BRIGHTFIELD PRIVATE LIMITED"))]
    assert zuordnung.ordne_datev_zu([_zahlung_246("Z12", "12-03")], [], belege, set()) == []


def test_243_ac3_github_quittung_findet_ihre_eur_abbuchung():
    """#243 AC-3: USD-Quittung von „GitHub, Inc.“ und EUR-Abbuchung „GITHUB, INC.“ einen Tag später im Kursband: ein Paar."""
    quittung = b("G1", brutto="12.34", datum="2026-11-01", aussteller="GitHub, Inc.", waehrung="USD")
    abbuchung = t("Z1", betrag=-1105, datum="2026-11-02T09:00:00+00:00", gegen="GITHUB, INC.")
    assert ordne_zu([abbuchung], [quittung], set()) == [("Z1", "G1", 1105, "name")]


# ==== #278: Speicher.ergaenze_wie, die nachgeladene Datei an dieselben Zahlungen wie die Mail =====================

def _ergaenze_278(tmp_path, *paare):
    from belege import zuordnung

    s = zuordnung.Speicher(tmp_path / "bewegungen.sqlite")
    s.speichere({}, list(paare), "2027-01-02T05:17:00+00:00")
    return s


def _zeilen_278(s) -> list[tuple]:
    db = sqlite3.connect(s.pfad)
    try:
        return sorted(tuple(z) for z in db.execute("SELECT finom_id, sha256, betrag, regel, zeitpunkt FROM zuordnung"))
    finally:
        db.close()


def test_278_ergaenze_wie_fuegt_zeile_wie_die_mail_ein(tmp_path):
    """AC-1: gleiche Zahlung, gleicher Betrag, gleiche Regel; die Zeile der Mail bleibt."""
    from belege import zuordnung

    s = _ergaenze_278(tmp_path, ("Z1", "MAIL", 11900, "eindeutig"))
    assert s.ergaenze_wie("MAIL", "DATEI", "2027-02-01T06:00:00+00:00") == 1
    assert _zeilen_278(s) == [("Z1", "DATEI", 11900, "eindeutig", "2027-02-01T06:00:00+00:00"),
                              ("Z1", "MAIL", 11900, "eindeutig", "2027-01-02T05:17:00+00:00")]
    db = sqlite3.connect(s.pfad)
    assert db.execute("SELECT programm FROM zuordnung WHERE sha256 = 'DATEI'").fetchone()[0] == zuordnung.PROGRAMM
    db.close()


def test_278_ergaenze_wie_datei_einer_anderen_zahlung_nichts_eingefuegt(tmp_path):
    """AC-6: gehört die Datei schon einer anderen Zahlung, wird nichts eingefügt."""
    s = _ergaenze_278(tmp_path, ("Z1", "MAIL", 11900, "eindeutig"), ("Z9", "DATEI", 11900, "manuell"))
    vorher = _zeilen_278(s)
    assert s.ergaenze_wie("MAIL", "DATEI", "2027-02-01T06:00:00+00:00") == 0
    assert _zeilen_278(s) == vorher


def test_278_ergaenze_wie_teilzahlungen_je_zahlung_mit_teilbetrag(tmp_path):
    """AC-8: je Zeile der Mail eine Zeile mit ihrem Teilbetrag und Regel `teil`."""
    s = _ergaenze_278(tmp_path, ("Z1", "MAIL", 5000, "teil"), ("Z2", "MAIL", 6900, "teil"))
    assert s.ergaenze_wie("MAIL", "DATEI", "2027-02-01T06:00:00+00:00") == 2
    assert [z[:4] for z in _zeilen_278(s) if z[1] == "DATEI"] == [("Z1", "DATEI", 5000, "teil"),
                                                                  ("Z2", "DATEI", 6900, "teil")]


def test_278_ergaenze_wie_wiederholt_ohne_doppel_und_ohne_aenderung(tmp_path):
    """Wiederholung: vorhandene gleiche Zeilen bleiben unverändert, nichts doppelt; Mail ohne Zuordnung: 0."""
    s = _ergaenze_278(tmp_path, ("Z1", "MAIL", 5000, "teil"), ("Z2", "MAIL", 6900, "teil"))
    s.ergaenze_wie("MAIL", "DATEI", "2027-02-01T06:00:00+00:00")
    vorher = _zeilen_278(s)
    assert s.ergaenze_wie("MAIL", "DATEI", "2027-03-01T06:00:00+00:00") == 0
    assert _zeilen_278(s) == vorher
    assert s.ergaenze_wie("ANDERE", "NOCH-EINE", "2027-03-01T06:00:00+00:00") == 0
    assert _zeilen_278(s) == vorher


@pytest.mark.parametrize("fall", ["einzeln", "sammel", "teil"])
def test_361_eigenbeleg_haengen_die_regeln_nie_an_eine_zahlung(fall):
    eigen, andere = _angaben_219(brutto="100.00"), _angaben_219(brutto="50.00")
    eigen.rechnungsnummer = "EB4711" if fall == "teil" else None
    zahlung = {"finom_id": "Z9", "datum": "2026-11-04", "betrag": {"einzeln": -10000, "sammel": -15000, "teil": -4000}[fall],
               "waehrung": "EUR", "status": "Completed", "gegenpartei": "Beispiel Werkstatt GmbH", "zweck": "EB4711" if fall == "teil" else ""}
    belege = [("a" * 64, eigen)] + ([("b" * 64, andere)] if fall == "sammel" else [])

    def paare():
        return {"einzeln": lambda: zuordnung.ordne_zu([zahlung], belege, set()),
                "sammel": lambda: zuordnung.ordne_sammel_zu([zahlung], belege, set()),
                "teil": lambda: zuordnung.ordne_teil_zu([zahlung], belege, set(), {})}[fall]()

    assert paare()  # dieselben Angaben als Rechnung ergeben ein Paar
    eigen.hinweis = "eigenbeleg"
    assert paare() == []


# ==== #383: Spätere Rechnung ersetzt den Eigenbeleg (ADR-0045), nur ergänzend in `einspruch` ====================
# Zahlung Z-E (−49,00 €, Anderer Händler KG) hat nur den Eigenbeleg E-EIGEN (Regel `eigenbeleg`); die Rechnung R-SPAET
# kommt später. Alle Daten erfunden.

JETZT_383 = "2026-12-20T08:00:00+00:00"


def _eigen_383(tmp_path, weitere=()):
    """Datenbank mit Z-E (Eigenbeleg E-EIGEN) und weiteren Zahlungen; gibt den Speicher zurück."""
    from conftest import zahlung, zahlungen_anlegen

    pfad = tmp_path / "bewegungen.sqlite"
    zahlungen_anlegen(pfad, [zahlung("Z-E", "2026-11-10", -4900, "Anderer Händler KG", "Kartenzahlung"), *weitere])
    s = zuordnung.Speicher(pfad)
    eigen = _angaben_219(None, brutto="49.00", datum="2026-11-10", aussteller="Anderer Händler KG")
    eigen.hinweis = "eigenbeleg"
    s.speichere({"E-EIGEN": eigen}, [], "2026-11-20T05:17:00+00:00")
    assert s.nachreichen("Z-E", "E-EIGEN", 4900, "2026-11-20T08:00:00+00:00", regel="eigenbeleg")
    return s


def _roh_383(pfad):
    db = sqlite3.connect(pfad)
    try:
        return db.execute("SELECT * FROM zuordnung ORDER BY finom_id, sha256").fetchall()
    finally:
        db.close()


def _geltend_383(s):
    return sorted(s.lese()[1])


def test_383_ac1_nachreichen_ersetzt_den_eigenbeleg_nur_ergaenzend(tmp_path):
    # GIVEN Z-E trägt nur den Eigenbeleg
    s = _eigen_383(tmp_path)
    vorher = _roh_383(s.pfad)
    assert s.nur_eigenbeleg() == {"Z-E"}
    # WHEN die Rechnung von Hand zugeordnet wird
    assert s.nachreichen("Z-E", "R-SPAET", 4900, JETZT_383, regel="manuell") is True
    # THEN zeigt die Zahlung nur auf die Rechnung, der Eigenbeleg ist ersetzt (fehlt wie „kein Beleg“)
    assert _geltend_383(s) == [("Z-E", "R-SPAET")]
    assert zuordnung.lies_ersetzt(s.pfad) == {"E-EIGEN": {"zeit": JETZT_383, "durch": "R-SPAET"}}
    assert "E-EIGEN" in zuordnung.lies_kein_beleg(s.pfad) and "R-SPAET" not in zuordnung.lies_kein_beleg(s.pfad)
    assert s.nur_eigenbeleg() == set()
    # THEN in `zuordnung` ist nichts geändert oder gelöscht, nur die neue Zeile dazu
    nachher = _roh_383(s.pfad)
    assert [z for z in nachher if z[1] != "R-SPAET"] == vorher and len(nachher) == len(vorher) + 1
    db = sqlite3.connect(s.pfad)
    try:
        zeilen = db.execute("SELECT ausloeser, finom_id, sha256, gilt, grund, regel FROM einspruch WHERE grund = 'ersetzt' "
                            "ORDER BY nr").fetchall()
    finally:
        db.close()
    assert zeilen == [("R-SPAET", None, "E-EIGEN", 0, "ersetzt", None), ("R-SPAET", "Z-E", "E-EIGEN", 0, "ersetzt", "eigenbeleg")]


def test_383_ac1_lauf_ersetzt_den_eigenbeleg_ueber_speichere(tmp_path):
    # GIVEN Z-E trägt nur den Eigenbeleg WHEN der Lauf die Rechnung nach Nummer zuordnet
    s = _eigen_383(tmp_path)
    s.speichere({"R-SPAET": _angaben_219("RE-2026-49", brutto="49.00", datum="2026-11-08")},
                [("Z-E", "R-SPAET", 4900, "nummer")], JETZT_383)
    # THEN ersetzt die Rechnung den Eigenbeleg
    assert _geltend_383(s) == [("Z-E", "R-SPAET")]
    assert zuordnung.lies_ersetzt(s.pfad) == {"E-EIGEN": {"zeit": JETZT_383, "durch": "R-SPAET"}}


def test_383_ac1_sammelzahlung_ersetzt_einmal(tmp_path):
    # GIVEN Z-E trägt nur den Eigenbeleg WHEN der Lauf zwei Rechnungen als Sammelzahlung zuordnet
    s = _eigen_383(tmp_path)
    s.speichere({}, [("Z-E", "R-A", 2900, "sammel_nummer"), ("Z-E", "R-B", 2000, "sammel_nummer")], JETZT_383)
    # THEN gelten beide, der Eigenbeleg ist einmal ersetzt (Auslöser die erste Rechnung)
    assert _geltend_383(s) == [("Z-E", "R-A"), ("Z-E", "R-B")]
    assert zuordnung.lies_ersetzt(s.pfad) == {"E-EIGEN": {"zeit": JETZT_383, "durch": "R-A"}}


def test_383_ac3_zweiter_eigenbeleg_ersetzt_nichts(tmp_path):
    s = _eigen_383(tmp_path)
    assert s.nachreichen("Z-E", "E-ZWEI", 4900, JETZT_383, regel="eigenbeleg") is False
    assert _geltend_383(s) == [("Z-E", "E-EIGEN")] and zuordnung.lies_ersetzt(s.pfad) == {}


def test_383_ac3_mit_weiterem_beleg_nimmt_die_zahlung_keine_rechnung(tmp_path):
    # GIVEN Z-E trägt neben dem Eigenbeleg noch einen weiteren Beleg (Stand von vor #383, direkt eingetragen)
    s = _eigen_383(tmp_path)
    db = sqlite3.connect(s.pfad)
    db.execute("INSERT INTO zuordnung VALUES ('Z-E', 'R-SCHON', 4900, 'name', '2026-11-21T05:17:00+00:00', 'alt')")
    db.commit()
    db.close()
    assert s.nur_eigenbeleg() == set()
    vorher = _roh_383(s.pfad)
    # WHEN noch eine Rechnung kommt THEN nimmt die Zahlung sie nicht, nichts ist ersetzt
    assert s.nachreichen("Z-E", "R-SPAET", 4900, JETZT_383, regel="manuell") is False
    assert _roh_383(s.pfad) == vorher and zuordnung.lies_ersetzt(s.pfad) == {}


def test_383_ac3_scheiterndes_ablegen_laesst_den_eigenbeleg_gelten(tmp_path):
    s = _eigen_383(tmp_path)
    vorher = _roh_383(s.pfad)

    def ablegen():
        raise OSError("Archiv nicht erreichbar")

    with pytest.raises(OSError):
        s.nachreichen("Z-E", "R-SPAET", 4900, JETZT_383, ablegen=ablegen, regel="manuell")
    assert _geltend_383(s) == [("Z-E", "E-EIGEN")] and _roh_383(s.pfad) == vorher
    assert zuordnung.lies_ersetzt(s.pfad) == {} and zuordnung.lies_kein_beleg(s.pfad) == {}


def test_383_ac7_ruecknahme_nimmt_die_ersetzung_nie_zurueck(tmp_path):
    # GIVEN die Rechnung hat den Eigenbeleg ersetzt
    s = _eigen_383(tmp_path)
    assert s.nachreichen("Z-E", "R-SPAET", 4900, JETZT_383, regel="manuell")
    # THEN am Eigenbeleg gibt es nichts zurückzunehmen
    assert s.stimmt_nicht_zurueck("E-EIGEN", "2026-12-21T08:00:00+00:00") is None
    # WHEN die Rechnung als „Kein Beleg“ markiert und das zurückgenommen wird
    assert s.stimmt_nicht("R-SPAET", "kein_beleg", "2026-12-21T08:01:00+00:00") == ["Z-E"]
    assert s.stimmt_nicht_zurueck("R-SPAET", "2026-12-21T08:02:00+00:00") == ["Z-E"]
    # THEN gilt die Rechnung wieder, und ein zweites Zurück findet nichts (die Ersetzung bleibt)
    assert s.stimmt_nicht_zurueck("R-SPAET", "2026-12-21T08:03:00+00:00") is None
    assert _geltend_383(s) == [("Z-E", "R-SPAET")] and "E-EIGEN" in zuordnung.lies_ersetzt(s.pfad)


def test_383_rechnung_geloest_eigenbeleg_kommt_nicht_zurueck(tmp_path):
    s = _eigen_383(tmp_path)
    assert s.nachreichen("Z-E", "R-SPAET", 4900, JETZT_383, regel="manuell")
    assert s.stimmt_nicht("R-SPAET", "falsche_zahlung", "2026-12-21T08:01:00+00:00") == ["Z-E"]
    assert _geltend_383(s) == [] and "E-EIGEN" in zuordnung.lies_ersetzt(s.pfad)


def test_383_eigenbeleg_zahlungen_lesen(tmp_path):
    # GIVEN Z-E nur mit Eigenbeleg, Z-N mit einem gewöhnlichen Beleg, Z-O offen, Z-ALT außerhalb des Zeitraums
    from conftest import zahlung

    s = _eigen_383(tmp_path, [zahlung("Z-N", "2026-11-11", -1000, "Muster GmbH"), zahlung("Z-O", "2026-11-12", -2000),
                              zahlung("Z-ALT", "2026-01-05", -3000, "Anderer Händler KG")])
    s.speichere({}, [("Z-N", "R-N", 1000, "name")], "2026-11-21T05:17:00+00:00")
    assert s.nachreichen("Z-ALT", "E-ALT", 3000, "2026-11-21T08:00:00+00:00", regel="eigenbeleg")
    # WHEN gelesen THEN genau Z-E mit dem Eigenbeleg, in den Feldern der offenen Zahlungen
    assert zuordnung.lies_eigenbeleg_zahlungen(s.pfad, "2026-06-01", "2026-12-31") == [
        {"finom_id": "Z-E", "datum": "2026-11-10", "betrag": -4900, "gegenpartei": "Anderer Händler KG",
         "zweck": "Kartenzahlung", "sha256": "E-EIGEN"}]
    assert zuordnung.lies_eigenbeleg_zahlungen(tmp_path / "fehlt.sqlite", "2026-01-01", "2026-12-31") == []
    assert not (tmp_path / "fehlt.sqlite").exists()
