"""Hinweis zu einer Zahlung (#205): Regel `deute`, Stand und Verlauf. AC-1 bis AC-4 der Spec
docs/specs/fast/hinweis-zahlung.md. Alle Sätze, Namen und Adressen erfunden."""

import sqlite3

import pytest

from belege import zahlungshinweis
from belege.zahlungshinweis import deute, stand

NAME = "Beispiel Lieferant GmbH"
JETZT = "2026-12-20T08:00:00+00:00"


# ==== AC-1: Adresse ================================================================================================

def test_205_ac1_adresse_ergibt_quelle_klein_mit_begruendung():
    v = deute("Die Rechnung kommt immer per Mail von Buchhaltung@Lieferant.example", NAME)
    assert v["aktion"] == {"aktion": "quelle", "adresse": "buchhaltung@lieferant.example"}
    assert v["begruendung"] == ("Im Hinweis steht die Adresse buchhaltung@lieferant.example. Vorschlag: Belege von "
                                f"dieser Adresse künftig {NAME} zuordnen.")


@pytest.mark.parametrize("name", ["", None, "PayPal Europe"])
def test_205_ac1_adresse_ohne_namen_kein_vorschlag(name):
    assert deute("Rechnung kommt von buchhaltung@lieferant.example", name) is None


# ==== AC-2: feste Gründe ===========================================================================================

def test_205_ac2_steuervorauszahlung_ist_finanzamt_ohne_immer():
    v = deute("Steuervorauszahlung, braucht keinen Beleg", NAME)
    assert v["aktion"] == {"aktion": "kein-beleg", "grund": "finanzamt", "immer": False}
    assert v["begruendung"] == "Im Hinweis steht „Steuervorauszahlung“. Vorschlag: Kein Beleg nötig – Zahlung ans Finanzamt."


@pytest.mark.parametrize("text,grund", [
    ("Privat bezahlt", "privat"), ("Kontoführungsgebühr der Bank", "bankgebuehr"),
    ("Übertrag aufs eigene Tagesgeldkonto", "umbuchung"), ("Umbuchung", "umbuchung"),
    ("Geld aufs eigene Konto", "umbuchung"), ("Kartengebühr", "bankgebuehr"), ("Finanzkasse", "finanzamt"),
    ("Gewerbesteuer", "finanzamt"), ("Umsatzsteuern Q3", "finanzamt"), ("Steuererstattung", "finanzamt"),
    ("Privatentnahme", "privat")])
def test_205_ac2_woerter_der_festen_gruende(text, grund):
    v = deute(text, NAME)
    assert v["aktion"] == {"aktion": "kein-beleg", "grund": grund, "immer": False}, text


# ==== AC-3: immer ==================================================================================================

def test_205_ac3_immer_mit_namen():
    v = deute("Das ist jeden Monat die Steuer, alle Zahlungen an die merken", NAME)
    assert v["aktion"] == {"aktion": "kein-beleg", "grund": "finanzamt", "immer": True}
    assert v["begruendung"] == ("Im Hinweis steht „Steuer“. Vorschlag: Kein Beleg nötig – Zahlung ans Finanzamt. "
                                f"Gilt für alle Zahlungen an {NAME}.")


def test_205_ac3_immer_ohne_namen_falsch():
    v = deute("Das ist jeden Monat die Steuer, alle Zahlungen an die merken", "")
    assert v["aktion"] == {"aktion": "kein-beleg", "grund": "finanzamt", "immer": False}
    assert "Gilt für alle" not in v["begruendung"]


# ==== AC-4: kein Vorschlag =========================================================================================

@pytest.mark.parametrize("text", [
    "Rechnung vom Steuerberater kommt noch", "nicht privat", "privat, Bankgebühr",
    "Von a@lieferant.example oder b@lieferant.example", "buchhaltung@lieferant.example wegen Steuer",
    "Gehört zur Rechnung vom 3.12.", "Steuerbüro schickt das", "Das ist keine Steuer, nicht vergessen"])
def test_205_ac4_kein_vorschlag(text):
    assert deute(text, NAME) is None, text


# ==== Stand und Verlauf ============================================================================================

@pytest.mark.parametrize("arten,erwartet", [
    ([], None), ([("hinweis", "x")], "wartet"), ([("hinweis", "x"), ("vorschlag", "y")], "vorschlag"),
    ([("hinweis", "x"), ("vorschlag", "y"), ("entscheidung", "uebernommen")], "erledigt"),
    ([("hinweis", "x"), ("vorschlag", "y"), ("entscheidung", "verworfen")], "verworfen"),
    ([("hinweis", "x"), ("vorschlag", "y"), ("entscheidung", "verworfen"), ("hinweis", "z")], "wartet")])
def test_205_stand_aus_dem_juengsten_eintrag(arten, erwartet):
    assert stand([{"art": a, "text": t} for a, t in arten]) == erwartet


def _db(tmp_path):
    pfad = tmp_path / "bewegungen.sqlite"
    sqlite3.connect(pfad).close()
    return pfad


def test_205_verlauf_speichern_entscheiden_und_lesen(tmp_path):
    pfad = _db(tmp_path)
    zahlungshinweis.speichere(pfad, "Z1", "Privat bezahlt", deute("Privat bezahlt", NAME), JETZT)
    zahlungshinweis.speichere(pfad, "Z2", "Kommt noch", None, JETZT)
    alle = zahlungshinweis.lies(pfad)
    z1 = alle["Z1"]
    assert [(e["art"], e["text"]) for e in z1] == [("hinweis", "Privat bezahlt"), ("vorschlag", z1[1]["text"])]
    assert z1[1]["aktion"] == {"aktion": "kein-beleg", "grund": "privat", "immer": False}
    assert z1[1]["bezug"] == z1[0]["nr"] and all(e["zeitpunkt"] == JETZT for e in z1)
    assert stand(alle["Z2"]) == "wartet"
    nr = z1[1]["nr"]
    assert zahlungshinweis.vorschlag(pfad, "Z1", nr) == (z1[1]["aktion"], True)
    assert zahlungshinweis.vorschlag(pfad, "Z1", z1[0]["nr"]) is None  # ein Hinweis ist kein Vorschlag
    assert zahlungshinweis.vorschlag(pfad, "Z2", nr) is None  # fremde Zahlung
    assert zahlungshinweis.entscheide(pfad, "Z1", nr, "uebernommen", JETZT) is True
    assert zahlungshinweis.entscheide(pfad, "Z1", nr, "verworfen", JETZT) is False
    assert zahlungshinweis.vorschlag(pfad, "Z1", nr) == (z1[1]["aktion"], False)
    z1 = zahlungshinweis.lies(pfad)["Z1"]
    assert (z1[-1]["art"], z1[-1]["text"], z1[-1]["bezug"]) == ("entscheidung", "uebernommen", nr)
    assert stand(z1) == "erledigt"
    db = sqlite3.connect(pfad)
    assert {z[0] for z in db.execute("SELECT programm FROM zahlung_hinweis")} == {zahlungshinweis.PROGRAMM}
    db.close()


def test_205_lesen_ohne_tabelle_legt_nichts_an(tmp_path):
    pfad = _db(tmp_path)
    assert zahlungshinweis.lies(pfad) == {} and zahlungshinweis.lies(tmp_path / "fehlt.sqlite") == {}
    assert zahlungshinweis.vorschlag(pfad, "Z1", 1) is None
    db = sqlite3.connect(pfad)
    assert db.execute("SELECT name FROM sqlite_master").fetchall() == []
    db.close()
    assert not (tmp_path / "fehlt.sqlite").exists()
